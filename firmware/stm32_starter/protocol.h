#ifndef VOLVO940_PROTOCOL_H
#define VOLVO940_PROTOCOL_H

/*
 * Development transport format.
 * CSV is used initially for easy inspection; binary framing can replace it
 * after the acquisition timing and channel map are validated.
 *
 * timestamp_us,rpm,maf_v,ect_v,o2_v,inj_pw_us,load_raw,vbat_v
 *
 * IMPORTANT: voltage fields are already engineering-unit values only after
 * a validated analog front-end and calibration. Never connect vehicle lines
 * directly to MCU ADC/GPIO pins.
 */
#define V940_PROTOCOL_VERSION 1
#define V940_CHANNEL_COUNT 8
#define V940_USB_BAUD 460800

typedef struct {
    unsigned long long timestamp_us;
    float rpm;
    float maf_v;
    float ect_v;
    float o2_v;
    unsigned int inj_pw_us;
    unsigned int load_raw;
    float vbat_v;
} V940Frame;

#endif
