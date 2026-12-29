// Exercise the same monotonic timeline used by the GTK drawing area.
#include "seek.c"

int main(void) {
    Seek s = {.started = 1000000, .scroll_speed = 50, .delay_ms = 500};
    g_assert_cmpint(title_offset(&s, 100, 1400000), ==, 0);
    g_assert_cmpint(title_offset(&s, 100, 2000000), ==, 25);
    set_hover(&s, TRUE, 2000000);
    g_assert_cmpint(title_offset(&s, 100, 9000000), ==, 25);
    set_hover(&s, FALSE, 9000000);
    g_assert_cmpint(title_offset(&s, 100, 9500000), ==, 50);
    g_assert_cmpint(title_offset(&s, 100, 10750000), ==, 100);
    g_assert_cmpint(title_offset(&s, 100, 11000000), ==, 0);
    set_hover(&s, TRUE, 11250000);
    set_hover(&s, FALSE, 12250000);
    g_assert_cmpint(title_offset(&s, 100, 12400000), ==, 0);
    s.delay_ms = 0;
    g_assert_cmpint(title_offset(&s, 100, 12500000), ==, 25);
    return 0;
}
