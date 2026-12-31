# Estado / Release status

| Comprobación | Estado |
| --- | --- |
| Original Debian packages and distribution manifest | PASS — exact copies |
| Node archive/control, 35 runtime files, pinned binaries and identity | PASS |
| Native probe and launcher verify | PASS |
| CP51 Core patch series and regenerated public identity constants | PASS |
| Public source full recompilation | Not repeated in publication |
| Linux desktop wallet installation and functionality | Previously tested; zero-balance recovery checked |
| Recovered spend of non-zero balance | Not tested |
| Windows and WSL2/WSLg EPBTC automatic installer | PASS — R4 completed resumed installation; local node and graphical wallet operational |
| Comunicación entre nodos / Node-to-node communication | Evaluated in a laboratory environment / Evaluada en laboratorio |
| Conectividad y sincronización por Internet público / Public Internet connectivity and synchronization | Not yet verified; can be evaluated when the public network is activated / Aún no verificadas; podrán evaluarse cuando se active la red pública |
| Active network launch | Not performed |

The original package report is preserved unchanged, including the historical fields public_release_authorized=false and node_corresponding_source_not_bundled=true. They described the earlier local distribution package, not the subsequent source consolidation and repository publication. No launch is inferred from public repository publication. The public identity is unchanged and no active blockchain database is included.

## Windows AMD64 · CP51 R4

Las pruebas de laboratorio realizadas arrojaron resultados satisfactorios. Consulta los [resultados y alcance](release/windows-amd64/EVIDENCIA_LABORATORIO.md) y el [instalador y fuentes](release/windows-amd64/). The performed laboratory tests yielded satisfactory results. Publishing these files does not activate the public network.
