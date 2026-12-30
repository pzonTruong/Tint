// Waybar CFFI v1. All GTK and D-Bus callbacks run on the main context.
#include <gtk/gtk.h>

const size_t wbcffi_version = 1;
typedef struct {
    void *module;
    const char *version;
    GtkContainer *(*root)(void *);
    void (*queue_update)(void *);
} Init;

#define PLAYER "org.mpris.MediaPlayer2.playerctld"
#define PATH "/org/mpris/MediaPlayer2"
#define IFACE "org.mpris.MediaPlayer2.Player"
#define INSET 8
typedef struct { const char *key, *value; } Entry;

typedef struct {
    GtkWidget *bar;
    GDBusConnection *bus;
    guint timer, animation;
    gboolean title_mode, playing;
    gint64 started, hover_started;
    int scroll_speed, delay_ms;
    gboolean pending, seekable, dragging;
    int height;
    double fraction;
    char *title;
    gint64 position, length;
    char *track;
} Seek;

static gboolean draw(GtkWidget *widget, cairo_t *cr, Seek *s) {
    GdkRGBA color;
    GtkStyleContext *style = gtk_widget_get_style_context(widget);
    gtk_style_context_get_color(style, gtk_style_context_get_state(style), &color);
    double width = gtk_widget_get_allocated_width(widget) - 2*INSET;
    double y = gtk_widget_get_allocated_height(widget)/2.0;
    double progress = s->dragging ? s->fraction : (s->length ? (double)s->position/s->length : 0);
    double x = INSET + width*progress;
    cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
    cairo_set_line_width(cr, s->height);
    cairo_set_source_rgba(cr, color.red, color.green, color.blue, 0.24);
    cairo_move_to(cr, INSET, y);
    cairo_line_to(cr, INSET+width, y);
    cairo_stroke(cr);
    if (s->length) {
        gdk_cairo_set_source_rgba(cr, &color);
        cairo_move_to(cr, INSET, y);
        cairo_line_to(cr, x, y);
        cairo_stroke(cr);
        if (s->seekable) {
            cairo_arc(cr, x, y, s->height/2.0 + (s->dragging ? 3 : 2), 0, 2*G_PI);
            cairo_fill(cr);
        }
    }
    if (s->dragging) {
        gint64 seconds = (gint64)(progress*s->length/G_USEC_PER_SEC);
        g_autofree char *stamp = g_strdup_printf("%"G_GINT64_FORMAT":%02"G_GINT64_FORMAT,
                                                seconds/60, seconds%60);
        PangoLayout *label = gtk_widget_create_pango_layout(widget, stamp);
        int w, h;
        pango_layout_get_pixel_size(label, &w, &h);
        // Keep the timestamp on the opposite side of the handle.
        double label_x = progress < 0.5 ? INSET+width-w : INSET;
        double label_y = y-h/2.0;
        if (width < 2*(w+12)) {
            label_x = INSET+(width-w)/2;
            label_y = MAX(0, y-h-s->height/2.0-2);
        }
        cairo_set_source_rgba(cr, 0.07, 0.07, 0.10, 0.95);
        cairo_rectangle(cr, label_x-3, label_y-1, w+6, h+2);
        cairo_fill(cr);
        cairo_set_source_rgb(cr, 1, 1, 1);
        cairo_move_to(cr, label_x, label_y);
        pango_cairo_show_layout(cr, label);
        g_object_unref(label);
    }
    return TRUE;
}

// Measure rendered glyphs, not bytes or character counts. The drawing area
// never requests the natural width of a track name.
static gboolean advance_title(gpointer data) {
    Seek *s = data;
    gtk_widget_queue_draw(s->bar);
    return G_SOURCE_CONTINUE;
}

static void set_hover(Seek *s, gboolean inside, gint64 now) {
    if (inside && !s->hover_started) {
        s->hover_started = now;
        g_clear_handle_id(&s->animation, g_source_remove);
    } else if (!inside && s->hover_started) {
        // Exclude the entire hover from both movement and end delays.
        s->started += now - s->hover_started;
        s->hover_started = 0;
    }
}

static gboolean title_crossing(GtkWidget *widget, GdkEventCrossing *event, Seek *s) {
    set_hover(s, event->type == GDK_ENTER_NOTIFY, g_get_monotonic_time());
    gtk_widget_queue_draw(widget);
    return FALSE;
}

static int title_offset(Seek *s, int overflow, gint64 now) {
    if (s->hover_started) now = s->hover_started;
    double seconds = (now - s->started)/(double)G_USEC_PER_SEC;
    double delay = s->delay_ms/1000.0;
    if (seconds >= 2*delay + (double)overflow/s->scroll_speed) {
        s->started = now;
        return 0;
    }
    return CLAMP((seconds-delay)*s->scroll_speed, 0, overflow);
}

static gboolean draw_title(GtkWidget *widget, cairo_t *cr, Seek *s) {
    if (!s->title || !*s->title) return TRUE;
    g_autoptr(PangoLayout) layout = gtk_widget_create_pango_layout(widget, s->title);
    pango_layout_set_single_paragraph_mode(layout, TRUE);
    int width, height;
    pango_layout_get_pixel_size(layout, &width, &height);
    int available = gtk_widget_get_allocated_width(widget)-12;
    int overflow = MAX(0, width-available);
    int offset = 0;
    if (overflow && s->playing) {
        if (!s->animation && !s->hover_started)
            s->animation = g_timeout_add(33, advance_title, s);
        offset = title_offset(s, overflow, g_get_monotonic_time());
    } else if (s->animation) {
        g_clear_handle_id(&s->animation, g_source_remove);
    }
    GdkRGBA color;
    GtkStyleContext *style = gtk_widget_get_style_context(widget);
    gtk_style_context_get_color(style, gtk_style_context_get_state(style), &color);
    gdk_cairo_set_source_rgba(cr, &color);
    cairo_rectangle(cr, 6, 0, available, gtk_widget_get_allocated_height(widget));
    cairo_clip(cr);
    cairo_move_to(cr, 6-offset, (gtk_widget_get_allocated_height(widget)-height)/2);
    pango_cairo_show_layout(cr, layout);
    return TRUE;
}

static void update_title(Seek *s, GVariant *props) {
    const char *title = "", *status = "";
    g_autoptr(GVariant) meta = props ? g_variant_lookup_value(props, "Metadata",
                                                            G_VARIANT_TYPE_VARDICT) : NULL;
    if (props) g_variant_lookup(props, "PlaybackStatus", "&s", &status);
    gboolean playing = g_str_equal(status, "Playing");
    if (meta && (playing || g_str_equal(status, "Paused")))
        g_variant_lookup(meta, "xesam:title", "&s", &title);
    if (s->playing == playing && g_strcmp0(title, s->title) == 0) return;
    s->playing = playing;
    s->started = s->hover_started ? s->hover_started : g_get_monotonic_time();
    g_free(s->title);
    s->title = g_strdup(title);
    g_auto(GStrv) artists = NULL;
    if (meta) g_variant_lookup(meta, "xesam:artist", "^as", &artists);
    g_autofree char *artist = artists ? g_strjoinv(", ", artists) : NULL;
    g_autofree char *tooltip = artist && *artist ? g_strconcat(title, "\n", artist, NULL)
                                                : g_strdup(title);
    gtk_widget_set_tooltip_text(s->bar, *title ? tooltip : NULL);
    gtk_widget_queue_draw(s->bar);
}

static void received(GObject *bus, GAsyncResult *res, gpointer data) {
    Seek *s = data;
    g_autoptr(GVariant) reply = g_dbus_connection_call_finish(G_DBUS_CONNECTION(bus), res, NULL);
    s->pending = FALSE;
    if (!s->bar) { // Waybar may have reloaded while the request was in flight.
        g_free(s);
        return;
    }
    g_autoptr(GVariant) props = reply ? g_variant_get_child_value(reply, 0) : NULL;
    const char *status = "";
    if (props) g_variant_lookup(props, "PlaybackStatus", "&s", &status);
    if (!g_str_equal(status, "Playing") && !g_str_equal(status, "Paused"))
        g_clear_pointer(&props, g_variant_unref);
    if (s->title_mode) {
        update_title(s, props);
        if (!s->title || !*s->title) g_clear_handle_id(&s->animation, g_source_remove);
        gtk_widget_set_visible(s->bar, s->title && *s->title);
        return;
    }
    g_autofree char *old_track = g_steal_pointer(&s->track);
    g_autofree char *old_title = g_steal_pointer(&s->title);
    gint64 old_length = s->length;
    s->length = s->position = 0;
    s->seekable = FALSE;
    if (props) {
        g_autoptr(GVariant) meta = g_variant_lookup_value(props, "Metadata", G_VARIANT_TYPE_VARDICT);
        gboolean can_seek = FALSE;
        if (meta && g_variant_lookup(meta, "mpris:length", "x", &s->length) &&
            s->length > 0 && g_variant_lookup(props, "Position", "x", &s->position)) {
            s->position = CLAMP(s->position, 0, s->length);
            g_variant_lookup(props, "CanSeek", "b", &can_seek);
            g_variant_lookup(meta, "xesam:title", "s", &s->title);
            s->seekable = can_seek && g_variant_lookup(meta, "mpris:trackid", "o", &s->track);
        } else {
            s->length = 0;
        }
    }
    gtk_widget_set_visible(s->bar, s->length > 0);
    // Some players reuse the same object path for every track.
    if (!s->seekable || g_strcmp0(s->track, old_track) ||
        g_strcmp0(s->title, old_title) || s->length != old_length)
        s->dragging = FALSE;
    gint64 at = s->position/G_USEC_PER_SEC, end = s->length/G_USEC_PER_SEC;
    g_autofree char *tip = g_strdup_printf("%"G_GINT64_FORMAT":%02"G_GINT64_FORMAT
        " / %"G_GINT64_FORMAT":%02"G_GINT64_FORMAT" · %s", at/60, at%60, end/60, end%60,
        s->seekable ? "Click or drag to seek" : "Seeking unavailable");
    gtk_widget_set_tooltip_text(s->bar, s->length ? tip : "No track duration");
    gtk_widget_queue_draw(s->bar);
}

static gboolean refresh(gpointer data) {
    Seek *s = data;
    if (!s->pending) {
        s->pending = TRUE;
        g_dbus_connection_call(s->bus, PLAYER, PATH, "org.freedesktop.DBus.Properties",
            "GetAll", g_variant_new("(s)", IFACE), G_VARIANT_TYPE("(a{sv})"),
            G_DBUS_CALL_FLAGS_NO_AUTO_START, 1000, NULL, received, s);
    }
    return G_SOURCE_CONTINUE;
}

static void preview(Seek *s, double x) {
    double width = MAX(1, gtk_widget_get_allocated_width(s->bar)-2*INSET);
    s->fraction = CLAMP((x-INSET)/width, 0, 1);
    gtk_widget_queue_draw(s->bar);
}

static gboolean motion(GtkWidget *widget, GdkEventMotion *event, Seek *s) {
    (void)widget;
    if (!s->dragging) return FALSE;
    preview(s, event->x);
    return TRUE;
}

static gboolean cancel(GtkWidget *widget, GdkEventGrabBroken *event, Seek *s) {
    (void)event;
    s->dragging = FALSE;
    gtk_widget_queue_draw(widget);
    return FALSE;
}

static gboolean clicked(GtkWidget *widget, GdkEventButton *event, Seek *s) {
    if (!s->seekable || event->button != 1) return FALSE;
    if (event->type == GDK_BUTTON_PRESS) {
        s->dragging = TRUE;
        preview(s, event->x);
        return TRUE;
    }
    if (event->type != GDK_BUTTON_RELEASE || !s->dragging) return FALSE;
    s->dragging = FALSE;
    preview(s, event->x);
    double fraction = s->fraction;
    // Bind the seek to this track. MPRIS rejects positions at or past the end.
    gint64 target = MIN((gint64)(fraction*s->length), s->length-1);
    g_dbus_connection_call(s->bus, PLAYER, PATH, IFACE, "SetPosition",
        g_variant_new("(ox)", s->track, target), NULL, G_DBUS_CALL_FLAGS_NO_AUTO_START,
        1000, NULL, NULL, NULL);
    s->position = target;
    gtk_widget_queue_draw(widget);
    return TRUE;
}

void *wbcffi_init(const Init *info, const void *entries, size_t count) {
    const Entry *options = entries;
    GDBusConnection *bus = g_bus_get_sync(G_BUS_TYPE_SESSION, NULL, NULL);
    if (!bus) return NULL;
    Seek *s = g_new0(Seek, 1);
    s->bus = bus;
    s->bar = gtk_drawing_area_new();
    gtk_widget_set_name(s->bar, "tint-seek");
    int width = 110;
    s->height = 4;
    s->scroll_speed = 30;
    s->delay_ms = 1250;
    for (size_t i = 0; i < count; ++i) {
        gint64 value = g_ascii_strtoll(options[i].value, NULL, 10);
        if (g_str_equal(options[i].key, "title-width")) {
            s->title_mode = TRUE;
            width = CLAMP(value, 64, 400);
        }
        if (g_str_equal(options[i].key, "scroll-speed")) s->scroll_speed = CLAMP(value, 5, 150);
        if (g_str_equal(options[i].key, "scroll-delay-ms")) s->delay_ms = CLAMP(value, 0, 10000);
        if (g_str_equal(options[i].key, "track-width")) width = CLAMP(value, 64, 320);
        if (g_str_equal(options[i].key, "track-height")) s->height = CLAMP(value, 2, 10);
    }
    gtk_widget_set_size_request(s->bar, width, 20);
    if (s->title_mode) {
        gtk_widget_set_name(s->bar, "tint-title");
        gtk_widget_add_events(s->bar, GDK_ENTER_NOTIFY_MASK | GDK_LEAVE_NOTIFY_MASK);
        g_signal_connect(s->bar, "enter-notify-event", G_CALLBACK(title_crossing), s);
        g_signal_connect(s->bar, "leave-notify-event", G_CALLBACK(title_crossing), s);
        g_signal_connect(s->bar, "draw", G_CALLBACK(draw_title), s);
    } else {
        gtk_widget_add_events(s->bar, GDK_BUTTON_PRESS_MASK | GDK_BUTTON_RELEASE_MASK |
                                     GDK_BUTTON1_MOTION_MASK);
        g_signal_connect(s->bar, "motion-notify-event", G_CALLBACK(motion), s);
        g_signal_connect(s->bar, "button-release-event", G_CALLBACK(clicked), s);
        g_signal_connect(s->bar, "grab-broken-event", G_CALLBACK(cancel), s);
        g_signal_connect(s->bar, "draw", G_CALLBACK(draw), s);
        g_signal_connect(s->bar, "button-press-event", G_CALLBACK(clicked), s);
    }
    gtk_container_add(info->root(info->module), s->bar);
    gtk_widget_set_no_show_all(s->bar, TRUE);
    s->timer = g_timeout_add(500, refresh, s);
    refresh(s);
    return s;
}

void wbcffi_deinit(Seek *s) {
    g_source_remove(s->timer);
    g_clear_handle_id(&s->animation, g_source_remove);
    g_signal_handlers_disconnect_by_data(s->bar, s);
    s->bar = NULL;
    g_free(s->track);
    g_free(s->title);
    g_object_unref(s->bus);
    if (!s->pending) g_free(s);
}
