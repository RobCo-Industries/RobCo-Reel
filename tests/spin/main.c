/* SPDX-License-Identifier: MIT */
/*
 * A test tape that hangs. It logs "tape: spinning", then loops with no
 * call into the kernel, so the hang rule must end it. It guards the
 * template's hang test: it proves the rule is on in the test card.
 */
#include <pipos/pip.h>

int pip_main(const pipos_startup_t *startup)
{
    volatile uint32_t n = 0;

    (void)startup;
    pip_printf("tape: spinning\n");
    for (;;) {
        n++;
    }
}
