/*
 * STM32G4 acquisition firmware — architectural skeleton.
 *
 * Intended target: STM32G474RE / NUCLEO-G474RE.
 * This file is NOT a complete, board-ready firmware image.
 * Create an STM32CubeIDE/CubeMX project, configure clocks, USB CDC or UART,
 * timer input capture, ADC+DMA, and then integrate these modules.
 *
 * No vehicle inputs are enabled by this skeleton.
 */
#include "main.h"
#include <stdint.h>
#include <stdio.h>
#include "protocol.h"

extern TIM_HandleTypeDef htim2;
extern ADC_HandleTypeDef hadc1;

/* Timer capture state: extend to 32-bit/64-bit timestamps in production. */
volatile uint32_t rpm_capture_ticks = 0;
volatile uint32_t injector_rise_ticks = 0;
volatile uint32_t injector_pw_ticks = 0;
volatile uint8_t rpm_capture_ready = 0;
volatile uint8_t injector_capture_ready = 0;

/* ADC DMA buffer; channel order must match the verified PCB schematic. */
#define ADC_CHANNELS 4
volatile uint16_t adc_dma[ADC_CHANNELS];

/* Replace with a monotonic microsecond clock backed by a free-running timer. */
static uint64_t micros64(void) {
    /* TODO: implement overflow-safe timer counter extension. */
    return 0;
}

/* HAL callback placeholders. Configure capture channels in CubeMX first. */
void HAL_TIM_IC_CaptureCallback(TIM_HandleTypeDef *htim) {
    if (htim->Instance != TIM2) return;

    /* TODO:
       - identify active channel
       - capture edge timestamps
       - calculate period / pulse width
       - reject glitches with a documented threshold
       - do not assume input polarity until measured
    */
}

void HAL_ADC_ConvCpltCallback(ADC_HandleTypeDef *hadc) {
    if (hadc->Instance == ADC1) {
        /* TODO: copy/process DMA buffer; apply calibrated scale factors. */
    }
}

static void emit_frame(void) {
    /*
     * TODO: serialize a frame over USB CDC/UART.
     * Do not printf from interrupt context.
     * Add a ring buffer and explicit dropped-frame counter.
     */
}

int main(void) {
    HAL_Init();
    SystemClock_Config();

    /* TODO: generated MX_GPIO_Init, MX_DMA_Init, MX_ADC1_Init,
       MX_TIM2_Init, and USB CDC init from CubeMX. */

    /* Deliberately do not start capture until input hardware is validated. */
    while (1) {
        emit_frame();
        HAL_Delay(50);
    }
}
