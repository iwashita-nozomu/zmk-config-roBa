"""Exercise the production Shift adapter against event fixtures."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


FAKE = r'''
#pragma once
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#define DT_HAS_COMPAT_STATUS_OKAY(c) 1
#define DT_NUM_INST_STATUS_OKAY(c) 1
#define DT_INST_PROP_LEN(i,p) 1
#define DT_INST_PHANDLE_BY_IDX(i,p,n) z_sticky
#define DEVICE_DT_NAME(n) "z_sticky"
#define DT_INST_PHA_BY_IDX(i,p,n,c) 0x700e1
#define BUILD_ASSERT(x) _Static_assert(x, #x)
#define ARG_UNUSED(x) (void)(x)
#define IS_ENABLED(x) 0
struct zmk_behavior_binding { const char *behavior_dev; uint32_t param1, param2; };
struct zmk_behavior_binding_event { uint32_t position; int64_t timestamp; uint8_t source, layer; };
struct behavior_driver_api {
    int (*binding_pressed)(struct zmk_behavior_binding *, struct zmk_behavior_binding_event);
    int (*binding_released)(struct zmk_behavior_binding *, struct zmk_behavior_binding_event);
};
struct device { const struct behavior_driver_api *api; };
#define BEHAVIOR_DT_INST_DEFINE(i,init,pm,data,cfg,lvl,prio,a) \
    static const struct device shift_device = {.api = a}
static int64_t now_ms;
static int64_t k_uptime_get(void) { return now_ms; }
static unsigned calls;
static int result;
static bool shift_down;
static struct zmk_behavior_binding_event forwarded;
static int zmk_behavior_invoke_binding(struct zmk_behavior_binding *b,
                                       struct zmk_behavior_binding_event event, bool down) {
    assert(strcmp(b->behavior_dev, "z_sticky") == 0);
    assert(b->param1 == 0x700e1 && b->param2 == 0);
    forwarded = event; shift_down = down; ++calls;
    return result;
}
'''

REPLAY = r'''
#include PRODUCTION_SOURCE
int main(void) {
    struct zmk_behavior_binding b = {.behavior_dev = "shift_hold"};
    /* Hold-tap supplies its old press timestamp even at a much later release. */
    struct zmk_behavior_binding_event e = {.position=22, .timestamp=1000, .source=1, .layer=3};
    const int64_t press_times[] = {1010, 1250, INT64_C(10000000000)};
    for (unsigned i=0; i<3; ++i) {
        now_ms = press_times[i]; result = 0;
        unsigned before = calls;
        assert(shift_device.api->binding_pressed(&b,e) == 0);
        /* An interrupting key handled next sees Shift without draining a queue. */
        assert(shift_down && calls == before+1);
        assert(forwarded.timestamp == now_ms);
        assert(forwarded.position == 22 && forwarded.source == 1 && forwarded.layer == 3);
        now_ms += 600;
        assert(shift_device.api->binding_released(&b,e) == 0);
        assert(!shift_down && calls == before+2);
        assert(forwarded.timestamp == now_ms && forwarded.timestamp+200 == now_ms+200);
        assert(e.timestamp == 1000); /* Do not mutate the caller's event. */
    }
    result = -12;
    assert(shift_device.api->binding_pressed(&b,e) == -12);
    assert(shift_device.api->binding_released(&b,e) == -12);
    return 0;
}
'''


class ChordTests(unittest.TestCase):
    def test_production_shift_precedes_next_key_and_refreshes_release_time(self):
        source = ROOT / "src/behavior_shift_hold.c"
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            (temp / "fake.h").write_text(FAKE)
            for name in re.findall(r"^#include <((?:drivers|zephyr|zmk)/[^>]+)>",
                                   source.read_text(), re.MULTILINE):
                header = temp / name
                header.parent.mkdir(parents=True, exist_ok=True)
                header.write_text('#include "fake.h"\n')
            (temp / "replay.c").write_text(REPLAY)
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra",
                            "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                            "-I", str(temp), f'-DPRODUCTION_SOURCE="{source}"',
                            str(temp / "replay.c"), "-o", str(temp / "replay")], check=True)
            subprocess.run([str(temp / "replay")], check=True)


if __name__ == "__main__":
    unittest.main()
