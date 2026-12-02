# Coop Memory Guard — primeira versão

Esta versão acrescenta uma proteção transacional em torno da execução interpretada de sprites do co-op nativo.

## O que mudou

- Adicionado `src/mods/coop/coop_memory_guard.c/.h`.
- O snapshot usa `ppu_saveload()` e `dma_saveload()` do próprio runtime. Não copia a estrutura `Ppu` inteira, pois ela contém estado do renderer do host e ponteiros que não devem ser restaurados como memória emulada.
- Também guarda/restaura `PpuRollbackResidue`, o estado pendente de inicialização do HDMA e o espelho `g_snesrecomp_last_hdmaen`.
- `run_normal_sprite()` passa a executar a rotina interpretada somente se o snapshot de PPU/DMA puder ser criado. Se a rotina não retornar pelo contrato esperado, restaura WRAM, CPU, PPU e DMA; depois remove e bloqueia aquele tipo de sprite, seguindo a proteção que já existia.
- Adicionada uma trilha CSV opcional para investigar chamadas de saída, commits de transição, níveis efetivamente carregados e rollbacks de sprite.
- O novo `.c` está incluído na lista `SMW_RUNTIME_SOURCES` do `CMakeLists.txt`.

## Ativar o log de diagnóstico

Abra o PowerShell na pasta raiz do projeto e execute:

```powershell
$env:SMW_COOP_MEMORY_GUARD_TRACE = Join-Path $PWD "coop-memory-guard.csv"
& ".\compiled\Super Mario World EXCOOP.exe"
```

O arquivo `coop-memory-guard.csv` é escrito na pasta raiz. As linhas mais úteis são:

- `ROOM_HOOK_SELECTED`: um jogador foi selecionado pela rotina de saída `$00:D273`.
- `ROOM_HOOK_DEFERRED` / `ROOM_HOOK_IGNORED`: a rotina foi chamada, mas aquele jogador não venceu a seleção ou não estava ativo.
- `ROOM_COMMIT`: o co-op publicou as coordenadas do jogador para o carregador de salas.
- `LEVEL_LOAD`: o runtime observou o identificador de fase efetivamente carregado em `$05:D8B7`.
- `SPRITE_ROLLBACK`: uma rotina de sprite falhou no contrato de retorno e WRAM/CPU/PPU/DMA foram restauradas.
- `SPRITE_GUARD_UNAVAILABLE`: o snapshot não pôde ser preparado e a rotina daquele sprite foi bloqueada em vez de ser executada sem proteção.

Os campos vazios de `destination_level`, `slot`, `sprite_type` ou `sprite_status` significam que não se aplicavam àquele evento.

## Compilar no Windows

1. Extraia o ZIP inteiro para uma pasta normal, sem mover arquivos internos.
2. Instale Visual Studio 2022 ou Build Tools com **Desenvolvimento para desktop com C++**, CMake e Python 3.9 ou mais novo.
3. Execute `BUILD_SMW_EXCOOP.bat`.
4. O executável resultante fica em `compiled\Super Mario World EXCOOP.exe`.

O pacote inclui `src/gen/` já gerado e os subprojetos `snesrecomp/` e `recomp-ui/` preenchidos. Por isso, a compilação normal não precisa regenerar o código e não precisa da ROM dentro do ZIP. Não execute o modo `regen` a menos que esteja fornecendo sua própria ROM original e verificada.

## Limites desta primeira versão

Este guard é uma camada de rollback, não uma prova geral de integridade da memória. Ele restaura a PPU/DMA quando a rotina interpretada de um sprite falha no contrato de retorno. Ele não tenta desfazer toda escrita gráfica de uma rotina que terminou normalmente: escritas normais em VRAM, CGRAM e OAM são parte do funcionamento do jogo, então não podem ser classificadas como corrupção usando apenas uma regra genérica.

O log de transições é diagnóstico; não bloqueia destinos de fase automaticamente. Todas as fases válidas do SMW precisam continuar acessíveis, então a seleção de saída precisa ser corrigida com evidência do evento que originou o destino incorreto.

A compilação completa com MSVC/Visual Studio não foi executada neste ambiente Linux. Os dois arquivos C alterados foram verificados com `gcc -fsyntax-only`; o teste de cobertura/idempotência dos hooks (`tools/test_coop_hooks.py`) passou. O teste de política do co-op (`tools/test_native_coop.py`) exibiu sua mensagem final de aprovação, mas o processo não encerrou dentro do limite de execução deste ambiente, então não é marcado aqui como teste concluído.
