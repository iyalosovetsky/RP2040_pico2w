/*

  st3215.c - plugin for M101, control of a Feetech/Waveshare ST3215 serial bus servo

  Part of grblHAL

  Copyright (c) 2026 Terje Io

  grblHAL is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  grblHAL is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with grblHAL. If not, see <http://www.gnu.org/licenses/>.

  Usage:
    M101 [P<id>] [Q<angle>]
    M102 [P<id>]   - open gripper  (ST3215_GRIPPER_ENABLE only, moves to $455)
    M103 [P<id>]   - close gripper (ST3215_GRIPPER_ENABLE only, moves to $456)

  If Q is specified the servo with the given id is moved to <angle> degrees.
  If Q is omitted the servo status is reported instead:
    [ST3215:<id>|A:<angle deg>|L:<load %>|V:<voltage V>|T:<temperature C>]
  If P is omitted ST3215_ID_DEFAULT is used.

  Moves (M101 Q, M102, M103) are synchronized with the motion planner: they
  run only after all previously queued G-code motion has finished, so
  "G1 X.. Y..  M103" closes the gripper once the arm has arrived. The servo
  move itself is not waited for - follow with G4 P<seconds> if the next
  motion must not start until the gripper has finished closing.

  The default id's angle is also appended to every "?" realtime status
  report as |ST3215:<angle>, e.g. <Idle|MPos:...|ST3215:120.40>. This value
  is refreshed by a periodic background poll (ST3215_POLL_MS), not read
  live on every "?", so it doesn't add UART round-trip latency to status
  reports.

  $-settings (shared by all servo ids, see $$):
    $450 - move speed, raw ST3215 steps/s (0 = max/uncontrolled speed).
    $451 - minimum allowed angle, degrees. M101 Q below this is rejected.
    $452 - maximum allowed angle, degrees. M101 Q above this is rejected.
    $455 - gripper open angle, degrees (M102).   ST3215_GRIPPER_ENABLE only.
    $456 - gripper close angle, degrees (M103).  ST3215_GRIPPER_ENABLE only.
  These are stored in NVS and reloaded on boot.

  The servo is driven over a dedicated hardware UART (ST3215_STREAM, default
  instance 0 = UART0, TX on GPIO0 / RX on GPIO1 unless overridden by the board
  map). ST3215 uses a single-wire half-duplex bus: tie the UART TX and RX pins
  together (a series resistor of a few hundred ohms to 1k on the TX side is the
  usual reference wiring) and connect the joined line to the servo signal pin.
  RX is kept disabled while transmitting so the echo of our own bytes on the
  shared line is not mistaken for a reply.

  Protocol reference: FEETECH SCServo (SMS/STS series) communication protocol.
  Packet: 0xFF 0xFF <id> <length> <instruction> <params...> <checksum>
  checksum = ~(id + length + instruction + params...) & 0xFF
  Reply:   0xFF 0xFF <id> <length> <error> <params...> <checksum>
*/

#include "driver.h"

#if ST3215_ENABLE

#include <string.h>

#include "serial.h"
#include "grbl/hal.h"
#include "grbl/protocol.h"
#include "grbl/nvs_buffer.h"
#include "grbl/task.h"
#include "grbl/state_machine.h"

#include "pico/time.h"

#ifndef ST3215_STREAM
#define ST3215_STREAM 0 // Hardware UART instance, see serial.c (0 = UART0).
#endif

#ifndef ST3215_BAUDRATE
#define ST3215_BAUDRATE 1000000 // Feetech STS/SMS factory default.
#endif

#ifndef ST3215_ID_DEFAULT
#define ST3215_ID_DEFAULT 1 // Used when M101 is issued without a P<id> word.
#endif

#ifndef ST3215_SPEED_DEFAULT
#define ST3215_SPEED_DEFAULT 200 // Default $450 value, raw steps/s. Conservative/slow.
#endif

#ifndef ST3215_GRIPPER_ENABLE
#define ST3215_GRIPPER_ENABLE 0 // M102/M103 gripper open/close presets.
#endif

#if ST3215_GRIPPER_ENABLE && ROTARY_TABLE_ENABLE
#error "ST3215_GRIPPER_ENABLE and ROTARY_TABLE_ENABLE both claim M102/M103"
#endif

#ifndef ST3215_GRIPPER_OPEN_DEFAULT
#define ST3215_GRIPPER_OPEN_DEFAULT  180.0f // Default $455 value, degrees.
#endif

#ifndef ST3215_GRIPPER_CLOSE_DEFAULT
#define ST3215_GRIPPER_CLOSE_DEFAULT 90.0f  // Default $456 value, degrees.
#endif

#ifndef ST3215_POLL_MS
#define ST3215_POLL_MS 500 // Background poll interval for the "?" status report field.
#endif

#define ST3215_HEADER           0xFF
#define ST3215_INST_READ        0x02
#define ST3215_INST_WRITE       0x03

#define ST3215_ADDR_TORQUE_ENABLE    40
#define ST3215_ADDR_GOAL_POSITION    42
#define ST3215_ADDR_PRESENT_POSITION 56 // Present Position(2)/Speed(2)/Load(2)/Voltage(1)/Temperature(1), addr 56-63.

#define ST3215_STATUS_LEN 8 // Bytes covering Position..Temperature, read in one transaction.

#define ST3215_POS_MAX     4095   // Full turn (360 degrees) resolution.
#define ST3215_SPEED_MAX   4095   // Raw ST3215 Goal Speed register max (steps/s).
#define ST3215_ANGLE_MAX   360.0f
#define ST3215_TIMEOUT_MS  20

typedef struct {
    float angle;         // degrees
    float load;           // signed percent of max torque, -100.0 .. 100.0
    float voltage;         // volts
    uint8_t temperature;    // degrees C
} st3215_status_t;

// $450-$452, see grbl/settings.h - reserved for private/local plugins.
#define Setting_ST3215_Speed     Setting_UserDefined_0
#define Setting_ST3215_AngleMin  Setting_UserDefined_1
#define Setting_ST3215_AngleMax  Setting_UserDefined_2
// $453/$454 are left to rotary_table.c, which can't be enabled together with the gripper anyway.
#define Setting_ST3215_GripOpen  Setting_UserDefined_5
#define Setting_ST3215_GripClose Setting_UserDefined_6

#define Gripper_Open  UserMCode_Generic2 // M102
#define Gripper_Close UserMCode_Generic3 // M103

typedef struct {
    uint16_t speed;
    float angle_min;
    float angle_max;
    float grip_open;
    float grip_close;
} st3215_settings_t;

static io_stream_t st3215_uart;
static user_mcode_ptrs_t user_mcode;
static on_report_options_ptr on_report_options;
static on_realtime_report_ptr on_realtime_report;
static nvs_address_t nvs_address;
static st3215_settings_t st3215_settings;

static uint8_t st3215_checksum (const uint8_t *buf, uint8_t len)
{
    uint16_t sum = 0;

    while(len--)
        sum += *buf++;

    return (uint8_t)(~sum & 0xFF);
}

// Fire-and-forget WRITE instruction, up to 8 data bytes.
static void st3215_write (uint8_t id, uint8_t addr, const uint8_t *data, uint8_t len)
{
    uint8_t packet[16], plen = 0, i;

    packet[plen++] = ST3215_HEADER;
    packet[plen++] = ST3215_HEADER;
    packet[plen++] = id;
    packet[plen++] = (uint8_t)(len + 3); // instruction + addr + data + checksum
    packet[plen++] = ST3215_INST_WRITE;
    packet[plen++] = addr;

    for(i = 0; i < len; i++)
        packet[plen++] = data[i];

    packet[plen] = st3215_checksum(&packet[2], plen - 2);
    plen++;

    st3215_uart.write_n(packet, plen);
    while(st3215_uart.get_tx_buffer_count());
}

// READ instruction, waits for and validates the status reply.
static bool st3215_read (uint8_t id, uint8_t addr, uint8_t len, uint8_t *out)
{
    uint8_t packet[8], plen = 0;
    uint8_t reply[6 + 8];
    uint16_t expected = (uint16_t)(len + 6);
    uint32_t start;

    if(len > 8)
        return false;

    packet[plen++] = ST3215_HEADER;
    packet[plen++] = ST3215_HEADER;
    packet[plen++] = id;
    packet[plen++] = 4; // instruction + addr + len + checksum
    packet[plen++] = ST3215_INST_READ;
    packet[plen++] = addr;
    packet[plen++] = len;
    packet[plen] = st3215_checksum(&packet[2], plen - 2);
    plen++;

    st3215_uart.write_n(packet, plen);
    while(st3215_uart.get_tx_buffer_count());

    st3215_uart.reset_read_buffer();
    st3215_uart.disable_rx(false);

    start = hal.get_elapsed_ticks();
    while(st3215_uart.get_rx_buffer_count() < expected) {
        if(hal.get_elapsed_ticks() - start > ST3215_TIMEOUT_MS)
            break;
    }

    st3215_uart.disable_rx(true);

    if(st3215_uart.get_rx_buffer_count() < expected)
        return false;

    for(uint16_t i = 0; i < expected; i++)
        reply[i] = (uint8_t)st3215_uart.read();

    if(reply[0] != ST3215_HEADER || reply[1] != ST3215_HEADER || reply[2] != id)
        return false;

    if(st3215_checksum(&reply[2], (uint8_t)(expected - 3)) != reply[expected - 1])
        return false;

    memcpy(out, &reply[5], len);

    return true;
}

// No reply to a status query: tell a dead line from a silent servo. Where TX and RX are joined on the bus (no
// adapter board), our own bytes come straight back with the receiver left on while sending, if both pins and
// the joint between them are good. 0x55 0xAA 0x33 0xCC is not a packet header: a servo on the bus ignores it.
// Then the TX pin driven as a plain output and read back: this is what showed GPIO0 dead on the arm's board.
// The RX pin is only pulled, never driven - behind a bus adapter board it is the adapter's output.
#ifndef ST3215_RX_GPIO
#define ST3215_RX_GPIO 1
#endif
#ifndef ST3215_TX_GPIO
#define ST3215_TX_GPIO 0
#endif

static void st3215_diagnose (uint8_t id)
{
    static const uint8_t probe[4] = { 0x55, 0xAA, 0x33, 0xCC };

    char buf[160];
    uint8_t got = 0, match = 0;
    uint32_t start;
    bool idle_high = gpio_get(ST3215_RX_GPIO);

    st3215_uart.reset_read_buffer();
    st3215_uart.disable_rx(false);
    st3215_uart.write_n(probe, sizeof(probe));
    while(st3215_uart.get_tx_buffer_count());

    start = hal.get_elapsed_ticks();
    while(st3215_uart.get_rx_buffer_count() < sizeof(probe) && hal.get_elapsed_ticks() - start <= 5);

    st3215_uart.disable_rx(true);

    while(st3215_uart.get_rx_buffer_count() && got < 16) {
        uint8_t c = (uint8_t)st3215_uart.read();
        if(got < sizeof(probe) && c == probe[got])
            match++;
        got++;
    }

    strcpy(buf, "ST3215 id ");
    strcat(buf, uitoa(id));
    strcat(buf, ": no reply. Port ");
    strcat(buf, st3215_uart.type == StreamType_Null ? "NOT OPEN" : "open");
    strcat(buf, ", line idle ");
    strcat(buf, idle_high ? "high" : "LOW");
    strcat(buf, ", own bytes back: ");
    strcat(buf, uitoa(match));
    strcat(buf, " of 4 (");
    strcat(buf, uitoa(got));
    strcat(buf, " received)");
    report_message(buf, Message_Info);

    // The same question without the UART: drive the TX pin as a plain output and look at both pins.
    // The line is held low for 1 ms, which a servo takes for a break and ignores.
    bool tx_lo, rx_lo, tx_hi, rx_hi, rx_dn, rx_up;
    gpio_function_t tx_fn = gpio_get_function(ST3215_TX_GPIO), rx_fn = gpio_get_function(ST3215_RX_GPIO);

    gpio_set_function(ST3215_TX_GPIO, GPIO_FUNC_SIO);
    gpio_set_dir(ST3215_TX_GPIO, GPIO_OUT);
    gpio_put(ST3215_TX_GPIO, 0);
    hal.delay_ms(1, NULL);
    tx_lo = gpio_get(ST3215_TX_GPIO); rx_lo = gpio_get(ST3215_RX_GPIO);
    gpio_put(ST3215_TX_GPIO, 1);
    hal.delay_ms(1, NULL);
    tx_hi = gpio_get(ST3215_TX_GPIO); rx_hi = gpio_get(ST3215_RX_GPIO);
    // TX released: does the RX pin follow its own pull resistors (nothing else holds the line) or stay put?
    gpio_set_dir(ST3215_TX_GPIO, GPIO_IN);
    gpio_disable_pulls(ST3215_TX_GPIO);
    gpio_pull_down(ST3215_RX_GPIO);
    hal.delay_ms(2, NULL);
    rx_dn = gpio_get(ST3215_RX_GPIO);
    gpio_pull_up(ST3215_RX_GPIO);
    hal.delay_ms(2, NULL);
    rx_up = gpio_get(ST3215_RX_GPIO);
    gpio_set_function(ST3215_RX_GPIO, rx_fn);
    gpio_set_function(ST3215_TX_GPIO, tx_fn);
    hal.delay_ms(1, NULL);
    st3215_uart.reset_read_buffer();

    strcpy(buf, "ST3215 pins (TX GPIO");
    strcat(buf, uitoa(ST3215_TX_GPIO));
    strcat(buf, ", RX GPIO");
    strcat(buf, uitoa(ST3215_RX_GPIO));
    strcat(buf, "): TX driven low reads ");
    strcat(buf, tx_lo ? "1" : "0");
    strcat(buf, ", RX then ");
    strcat(buf, rx_lo ? "1" : "0");
    strcat(buf, "; TX high reads ");
    strcat(buf, tx_hi ? "1" : "0");
    strcat(buf, ", RX then ");
    strcat(buf, rx_hi ? "1" : "0");
    strcat(buf, "; TX released: RX pulled down ");
    strcat(buf, rx_dn ? "1" : "0");
    strcat(buf, ", pulled up ");
    strcat(buf, rx_up ? "1" : "0");
    report_message(buf, Message_Info);
}

static bool st3215_set_angle (uint8_t id, float angle)
{
    uint8_t torque_on = 1;
    uint8_t data[6];
    int32_t pos = (int32_t)((angle / ST3215_ANGLE_MAX) * ST3215_POS_MAX + 0.5f);

    if(pos < 0)
        pos = 0;
    if(pos > ST3215_POS_MAX)
        pos = ST3215_POS_MAX;

    st3215_write(id, ST3215_ADDR_TORQUE_ENABLE, &torque_on, 1);

    // Goal Position (42-43), Goal Time (44-45, left at 0 so Goal Speed governs
    // the move instead), Goal Speed (46-47) - written together in one packet.
    data[0] = (uint8_t)(pos & 0xFF);
    data[1] = (uint8_t)((pos >> 8) & 0xFF);
    data[2] = 0;
    data[3] = 0;
    data[4] = (uint8_t)(st3215_settings.speed & 0xFF);
    data[5] = (uint8_t)((st3215_settings.speed >> 8) & 0xFF);

    st3215_write(id, ST3215_ADDR_GOAL_POSITION, data, 6);

    return true;
}

static bool st3215_get_status (uint8_t id, st3215_status_t *status)
{
    uint8_t data[ST3215_STATUS_LEN];
    uint16_t pos, load_raw;

    if(!st3215_read(id, ST3215_ADDR_PRESENT_POSITION, ST3215_STATUS_LEN, data))
        return false;

    pos = (uint16_t)data[0] | ((uint16_t)data[1] << 8);
    status->angle = (float)pos * ST3215_ANGLE_MAX / (float)ST3215_POS_MAX;

    // Present Load (offset 4-5): bits 0-9 magnitude (1000 = 100%), bit 10 direction/sign.
    load_raw = (uint16_t)data[4] | ((uint16_t)data[5] << 8);
    status->load = (float)(load_raw & 0x3FF) / 10.0f;
    if(load_raw & 0x400)
        status->load = -status->load;

    status->voltage = (float)data[6] / 10.0f; // Present Voltage (offset 6): units of 0.1V.
    status->temperature = data[7];            // Present Temperature (offset 7): degrees C.

    return true;
}

// Lean 2-byte read, used by the background poll so it doesn't tie up the
// shared UART as long as the full 8-byte st3215_get_status() read.
static bool st3215_get_angle (uint8_t id, float *angle)
{
    uint8_t data[2];

    if(!st3215_read(id, ST3215_ADDR_PRESENT_POSITION, 2, data))
        return false;

    *angle = (float)((uint16_t)data[0] | ((uint16_t)data[1] << 8)) * ST3215_ANGLE_MAX / (float)ST3215_POS_MAX;

    return true;
}

// The board's own RGB LED as a status light, for a servo whose TX is the RGB header's data pin (the SKR Pico's
// GPIO24, see my_machine.h): the LED hangs on that very line, takes the servo's packets for colour data and ends
// up bright white. So after every poll the LED is told its colour again, over the same pin, by the same PIO UART:
//   red     from power-up until the firmware runs (the first poll),
//   green   running,
//   violet  alarm.
// A WS2812 bit is a high pulse, short for 0 and long for 1. With the pad's output inverted (idle low, start bit
// high) one UART byte at 3.2 Mbaud is two such bits of five bit times each: start + d0..d3 is the first (high for
// 1 or 3 bit times, 0.31 or 0.94 us), d4..d7 + stop the second. The line is held low for 300 us before and after,
// which is the LED's reset/latch. The servo sees all of this too; nothing in it can pass for a packet - a packet
// starts with two 0xFF bytes, 9 us of high line each at its 1 Mbaud, and this never stays high for even 1 us.
#ifndef ST3215_STATUS_LED
#define ST3215_STATUS_LED 0
#endif

#if ST3215_STATUS_LED

#ifndef ST3215_LED_LEVEL
#define ST3215_LED_LEVEL 64 // of 255: a quarter of full brightness
#endif
#define ST3215_LED_BAUDRATE 3200000
#define ST3215_LED_RESET_US 300

typedef enum {
    StatusLed_Starting = 0,
    StatusLed_Running,
    StatusLed_Alarm
} status_led_t;

static void status_led_paint (status_led_t state)
{
    static const uint8_t grb[][3] = { // the LED takes green first
        { 0, ST3215_LED_LEVEL, 0 },                         // red
        { ST3215_LED_LEVEL, 0, 0 },                         // green
        { 0, (ST3215_LED_LEVEL * 5) / 8, ST3215_LED_LEVEL } // violet
    };

    uint8_t frame[12], n = 0;

    if(st3215_uart.type == StreamType_Null)
        return;

    for(uint_fast8_t i = 0; i < 3; i++) {
        for(int_fast8_t shift = 6; shift >= 0; shift -= 2) {
            uint8_t pair = (grb[state][i] >> shift) & 0x03; // two bits, the upper one goes out first
            // on the inverted line a data bit of 0 is high: d0,d1 carry the first bit, d5,d6 the second
            frame[n++] = 0x8C | (pair & 0x02 ? 0x00 : 0x03) | (pair & 0x01 ? 0x00 : 0x60);
        }
    }

    while(st3215_uart.get_tx_buffer_count());

    st3215_uart.set_baud_rate(ST3215_LED_BAUDRATE);
    gpio_set_outover(ST3215_TX_GPIO, GPIO_OVERRIDE_INVERT);
    busy_wait_us(ST3215_LED_RESET_US);

    st3215_uart.write_n(frame, sizeof(frame));
    while(st3215_uart.get_tx_buffer_count());
    busy_wait_us(ST3215_LED_RESET_US);

    gpio_set_outover(ST3215_TX_GPIO, GPIO_OVERRIDE_NORMAL);
    st3215_uart.set_baud_rate(ST3215_BAUDRATE);
}

#endif // ST3215_STATUS_LED

static float st3215_report_angle = 0.0f;
static bool st3215_report_valid = false;

static void st3215_poll (void *data)
{
    float angle;

    if((st3215_report_valid = st3215_get_angle(ST3215_ID_DEFAULT, &angle)))
        st3215_report_angle = angle;

#if ST3215_STATUS_LED
    // Now the bus is quiet, and whatever went over it since the last time is no longer the LED's colour.
    status_led_paint((state_get() & (STATE_ALARM|STATE_ESTOP)) ? StatusLed_Alarm : StatusLed_Running);
#endif

    task_add_delayed(st3215_poll, NULL, ST3215_POLL_MS);
}

static inline bool is_gripper_mcode (user_mcode_t mcode)
{
#if ST3215_GRIPPER_ENABLE
    return mcode == Gripper_Open || mcode == Gripper_Close;
#else
    return false;
#endif
}

static user_mcode_type_t mcode_check (user_mcode_t mcode)
{
    return mcode == UserMCode_Generic1 || is_gripper_mcode(mcode)
                     ? UserMCode_Normal
                     : (user_mcode.check ? user_mcode.check(mcode) : UserMCode_Unsupported);
}

static status_code_t mcode_validate (parser_block_t *gc_block)
{
    status_code_t state = Status_OK;

    if(gc_block->user_mcode == UserMCode_Generic1) {

        if(gc_block->words.p && (!isintf(gc_block->values.p) || gc_block->values.p < 0.0f || gc_block->values.p > 253.0f))
            state = Status_GcodeValueOutOfRange;

        if(state == Status_OK && gc_block->words.q &&
            (gc_block->values.q < st3215_settings.angle_min || gc_block->values.q > st3215_settings.angle_max))
            state = Status_GcodeValueOutOfRange;

        // Only moves wait for queued motion; a status query (no Q) answers immediately.
        gc_block->user_mcode_sync = gc_block->words.q;
        gc_block->words.p = gc_block->words.q = Off;

    } else if(is_gripper_mcode(gc_block->user_mcode)) {

        if(gc_block->words.p && (!isintf(gc_block->values.p) || gc_block->values.p < 0.0f || gc_block->values.p > 253.0f))
            state = Status_GcodeValueOutOfRange;

        gc_block->user_mcode_sync = true;
        gc_block->words.p = Off;

    } else
        state = Status_Unhandled;

    return state == Status_Unhandled && user_mcode.validate ? user_mcode.validate(gc_block) : state;
}

static void mcode_execute (uint_fast16_t state, parser_block_t *gc_block)
{
    if(gc_block->user_mcode == UserMCode_Generic1) {

        uint8_t id = gc_block->words.p ? (uint8_t)gc_block->values.p : ST3215_ID_DEFAULT;

        if(gc_block->words.q)
            st3215_set_angle(id, gc_block->values.q);
        else {

            st3215_status_t status;
            char buf[64];

            if(st3215_get_status(id, &status)) {
                strcpy(buf, "[ST3215:");
                strcat(buf, uitoa(id));
                strcat(buf, "|A:");
                strcat(buf, ftoa(status.angle, 2));
                strcat(buf, "|L:");
                strcat(buf, ftoa(status.load, 1));
                strcat(buf, "|V:");
                strcat(buf, ftoa(status.voltage, 1));
                strcat(buf, "|T:");
                strcat(buf, uitoa(status.temperature));
                strcat(buf, "]" ASCII_EOL);
                hal.stream.write(buf);
            } else
                st3215_diagnose(id);
        }

    } else if(is_gripper_mcode(gc_block->user_mcode)) {

        uint8_t id = gc_block->words.p ? (uint8_t)gc_block->values.p : ST3215_ID_DEFAULT;

        st3215_set_angle(id, gc_block->user_mcode == Gripper_Open ? st3215_settings.grip_open : st3215_settings.grip_close);

    } else if(user_mcode.execute)
        user_mcode.execute(state, gc_block);
}

static status_code_t set_speed (setting_id_t id, uint_fast16_t value)
{
    st3215_settings.speed = (uint16_t)value;

    return Status_OK;
}

static uint32_t get_speed (setting_id_t id)
{
    return st3215_settings.speed;
}

static status_code_t set_angle_limit (setting_id_t id, float value)
{
    if(id == Setting_ST3215_AngleMin)
        st3215_settings.angle_min = value;
    else
        st3215_settings.angle_max = value;

    return Status_OK;
}

static float get_angle_limit (setting_id_t id)
{
    return id == Setting_ST3215_AngleMin ? st3215_settings.angle_min : st3215_settings.angle_max;
}

#if ST3215_GRIPPER_ENABLE

static status_code_t set_grip_angle (setting_id_t id, float value)
{
    if(id == Setting_ST3215_GripOpen)
        st3215_settings.grip_open = value;
    else
        st3215_settings.grip_close = value;

    return Status_OK;
}

static float get_grip_angle (setting_id_t id)
{
    return id == Setting_ST3215_GripOpen ? st3215_settings.grip_open : st3215_settings.grip_close;
}

#endif

static const setting_detail_t st3215_settings_detail[] = {
    { Setting_ST3215_Speed, Group_General, "ST3215 servo speed", "steps/s", Format_Int16, "####0", "0", "4095", Setting_IsExtendedFn, set_speed, get_speed, NULL },
    { Setting_ST3215_AngleMin, Group_General, "ST3215 minimum angle", "deg", Format_Decimal, "##0.0", "0", "360", Setting_IsExtendedFn, set_angle_limit, get_angle_limit, NULL },
    { Setting_ST3215_AngleMax, Group_General, "ST3215 maximum angle", "deg", Format_Decimal, "##0.0", "0", "360", Setting_IsExtendedFn, set_angle_limit, get_angle_limit, NULL },
#if ST3215_GRIPPER_ENABLE
    { Setting_ST3215_GripOpen, Group_General, "Gripper open angle", "deg", Format_Decimal, "##0.0", "0", "360", Setting_IsExtendedFn, set_grip_angle, get_grip_angle, NULL },
    { Setting_ST3215_GripClose, Group_General, "Gripper close angle", "deg", Format_Decimal, "##0.0", "0", "360", Setting_IsExtendedFn, set_grip_angle, get_grip_angle, NULL },
#endif
};

static const setting_descr_t st3215_settings_descr[] = {
    { Setting_ST3215_Speed, "Move speed for M101 Q<angle>, in raw ST3215 Goal Speed units (steps/s out of 4096 per revolution). 0 = maximum/uncontrolled speed." },
    { Setting_ST3215_AngleMin, "Minimum angle allowed for M101 Q<angle>. Moves requesting a lower angle are rejected." },
    { Setting_ST3215_AngleMax, "Maximum angle allowed for M101 Q<angle>. Moves requesting a higher angle are rejected." },
#if ST3215_GRIPPER_ENABLE
    { Setting_ST3215_GripOpen, "Servo angle M102 moves the gripper to (open)." },
    { Setting_ST3215_GripClose, "Servo angle M103 moves the gripper to (closed)." },
#endif
};

static void st3215_settings_save (void)
{
    hal.nvs.memcpy_to_nvs(nvs_address, (uint8_t *)&st3215_settings, sizeof(st3215_settings_t), true);
}

static void st3215_settings_restore (void)
{
    st3215_settings.speed = ST3215_SPEED_DEFAULT;
    st3215_settings.angle_min = 0.0f;
    st3215_settings.angle_max = ST3215_ANGLE_MAX;
    st3215_settings.grip_open = ST3215_GRIPPER_OPEN_DEFAULT;
    st3215_settings.grip_close = ST3215_GRIPPER_CLOSE_DEFAULT;

    st3215_settings_save();
}

static void st3215_settings_load (void)
{
    bool valid;

    if(hal.nvs.memcpy_from_nvs((uint8_t *)&st3215_settings, nvs_address, sizeof(st3215_settings_t), true) != NVS_TransferResult_OK)
        st3215_settings_restore();

    // Guard against a corrupted NVS sector (e.g. disturbed by a firmware reflash)
    // silently arming a bogus angle range.
    valid = st3215_settings.speed <= ST3215_SPEED_MAX &&
            st3215_settings.angle_min >= 0.0f && st3215_settings.angle_min <= ST3215_ANGLE_MAX &&
            st3215_settings.angle_max >= 0.0f && st3215_settings.angle_max <= ST3215_ANGLE_MAX &&
            st3215_settings.angle_min <= st3215_settings.angle_max &&
            st3215_settings.grip_open >= 0.0f && st3215_settings.grip_open <= ST3215_ANGLE_MAX &&
            st3215_settings.grip_close >= 0.0f && st3215_settings.grip_close <= ST3215_ANGLE_MAX;

    if(!valid)
        st3215_settings_restore();
}

static void onRealtimeReport (stream_write_ptr stream_write, report_tracking_flags_t report)
{
    if(st3215_report_valid) {
        char buf[24];
        strcpy(buf, "|ST3215:");
        strcat(buf, ftoa(st3215_report_angle, 2));
        stream_write(buf);
    }

    if(on_realtime_report)
        on_realtime_report(stream_write, report);
}

static void onReportOptions (bool newopt)
{
    on_report_options(newopt);

    if(!newopt)
        report_plugin("ST3215 servo", "0.04");
}

void st3215_init (void)
{
    static setting_details_t setting_details = {
        .settings = st3215_settings_detail,
        .n_settings = sizeof(st3215_settings_detail) / sizeof(setting_detail_t),
        .descriptions = st3215_settings_descr,
        .n_descriptions = sizeof(st3215_settings_descr) / sizeof(setting_descr_t),
        .save = st3215_settings_save,
        .load = st3215_settings_load,
        .restore = st3215_settings_restore
    };

    const io_stream_t *stream;

    if((stream = stream_open_instance(ST3215_STREAM, ST3215_BAUDRATE, NULL, "ST3215 servo")) == NULL)
        stream = stream_null_init(ST3215_BAUDRATE);

    memcpy(&st3215_uart, stream, sizeof(io_stream_t));

    st3215_uart.disable_rx(true);
    st3215_uart.set_enqueue_rt_handler(stream_buffer_all);

#if ST3215_STATUS_LED
    status_led_paint(StatusLed_Starting);
#endif

    if((nvs_address = nvs_alloc(sizeof(st3215_settings_t))))
        settings_register(&setting_details);

    memcpy(&user_mcode, &grbl.user_mcode, sizeof(user_mcode_ptrs_t));

    grbl.user_mcode.check = mcode_check;
    grbl.user_mcode.validate = mcode_validate;
    grbl.user_mcode.execute = mcode_execute;

    on_report_options = grbl.on_report_options;
    grbl.on_report_options = onReportOptions;

    on_realtime_report = grbl.on_realtime_report;
    grbl.on_realtime_report = onRealtimeReport;

    task_add_delayed(st3215_poll, NULL, ST3215_POLL_MS);
}

#endif // ST3215_ENABLE
