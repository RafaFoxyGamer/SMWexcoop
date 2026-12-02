#ifndef SMW_COOP_SIMULATION_H
#define SMW_COOP_SIMULATION_H
#include <stdbool.h>
#include "cpu_state.h"
void SmwCoopSimulationBegin(void);
void SmwCoopSimulationEnd(void);
/* 1 while the player is inside a Yoshi's mouth (swallowed by the tongue): the presentation hides it. */
struct CoopMachine;
bool SmwCoopCarryHidden(unsigned player,const struct CoopMachine *m);
uint32_t SmwCoopSimulationHook(CpuState *cpu,uint32_t pc);
#endif
