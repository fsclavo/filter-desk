# Revisión de arquitectura — FilterDesk 0.90.2

**Documento:** `docs/ARCHITECTURE_REVIEW_2026-12-09.md`  
**Fecha:** 2026-12-09  
**Commit revisado:** `0bef5e0` (v0.90.2)  
**Tipo:** revisión estática de solo lectura

> **Estado:** documento histórico. Describe el estado de v0.90.2; la mayoría de
> sus hallazgos de aplicación (A1–A5, M6–M9) se implementaron en v0.90.3. Los
> ítems parkeados y el estado vivo se mantienen en `docs/BACKLOG.md`.

**Alcance y método.** Revisión estática sobre 50.560 líneas Python en `src/filterdesk`, 27.849 en tests, 55 ADR y documentación de blueprint/QA. Se hizo inventario completo, grafo de imports con AST, lectura dirigida de módulos clave, docs y configuración de CI. **No se modificó código fuente durante el análisis; este informe se añade como documento.** Las cifras de tests y mutación son las declaradas por la configuración y la documentación, no una ejecución local.

**Etiquetas:** `[SPEC]` documentación · `[CÓDIGO]` verificado · `[INFERENCIA]` deducción · `[FALTA INFO]` sin evidencia suficiente.

---

## 1. Resumen ejecutivo

- **El núcleo está bien arquitecturado.** `domain`, `analysis` y `synthesis` están separados de verdad, sin Qt ni scikit-rf filtrados, y con contratos de `import-linter` en CI. Solo el adaptador `analysis/adapters/skrf_analyzer.py` importa `skrf`. `[CÓDIGO]`
- **La calidad de pruebas y documentación es excepcional para el tamaño del proyecto:** 142 módulos de test, 1.132 funciones `test_`, gate de cobertura ≥80 %, mutación reportada del 94 %, tests de propiedades, inyección de fallos y ciclo de vida de hilos. `[CÓDIGO]`/`[SPEC]`
- **La deuda principal está en la capa de aplicación y presentación, no en el dominio.** `MainWindow` tiene 2.985 líneas y 137 métodos; `widgets.py` tiene 6.021 líneas y 30 diálogos. Juntos concentran el 62 % del código GUI. `[CÓDIGO]`
- **Hay duplicación funcional real:** un motor de transformadores completo (`transformer.py`) que producción no usa, otro `ABCD→S` paralelo en `coupled_line.py`, conversiones dB/constantes repetidas y cinco handlers CLI de sistemas casi clonados. `[CÓDIGO]`
- **`services` es un cajón de sastre:** mezcla aplicación, síntesis de sistemas, diseño físico/EM, persistencia, VNA y reportes. La segregación por dominio es real en el núcleo, difusa en la periferia. `[CÓDIGO]`
- **No es un “big ball of mud” ni requiere reescritura.** Es un monolito de escritorio con núcleo modular y una capa de aplicación/presentación enredada. La estrategia correcta es poner límites donde ya hay módulos, no añadir capas nuevas. `[INFERENCIA]`
- **Veredicto global: 3,1/5.** Aprueba con holgura en pruebas y núcleo; suspende en duplicidad y claridad de límites de aplicación.

---

## 2. Veredicto y scorecard

| Dimensión | Nota | Justificación |
|---|---:|---|
| Alineación con el propósito | **4/5** | README, blueprint y funcionalidad coinciden en lo esencial. `.lct` está parkeado y NFR-3 no está medido. |
| Claridad de límites | **3/5** | Núcleo excelente; GUI→services no se cumple y `services` mezcla responsabilidades. |
| Cohesión | **3/5** | `domain`/`analysis`/`synthesis` alta; `services` baja; `MainWindow` y `widgets.py` son misceláneos. |
| Acoplamiento | **3/5** | Núcleo bajo y verificado; GUI con fan-out de 54/53 módulos internos; sistema con dispatch por `isinstance`. |
| Duplicidad | **2/5** | Motor transformer duplicado, `ABCD→S` duplicado, dB/constantes repetidas, handlers CLI clonados. |
| Testabilidad y robustez | **4/5** | Suite muy fuerte; faltan benchmarks de rendimiento y la cancelación de análisis no es cooperativa. |
| Evolutividad | **3/5** | Cambios locales en el núcleo; añadir un tipo de sistema obliga a tocar 9 módulos; cambios GUI son caros. |

**Veredicto.** FilterDesk es un **monolito modular de escritorio con un núcleo sano**. La arquitectura declarada (dominio canónico, análisis como adaptador, GUI/matemática/IO separados) se cumple en lo fundamental, pero se erosionó en la capa de aplicación: la GUI orquesta casos de uso, el CLI los reimplementa y `services` absorbió responsabilidades de dominio, adaptadores y reporting. No hay señales de reescritura; sí de refactor incremental con alto retorno.

---

## 3. Datos faltantes y supuestos

| Dato | Estado | Supuesto usado |
|---|---|---|
| Tamaño y experiencia del equipo | `[FALTA INFO]` | Equipo pequeño o un solo desarrollador; priorizo mantenibilidad sobre paralelismo. |
| Ejecución local de tests/builds | No realizada | Las cifras de tests, cobertura y mutación provienen de CI/docs, no de una corrida propia. |
| Rendimiento real (NFR-3) | `[FALTA INFO]` | No hay benchmark; no afirmo que se cumpla el objetivo de 50–200 ms. |
| Consumidores externos de la API interna | `[FALTA INFO]` | Asumo que `design_transformer`/`TransformerDesign` no son API pública contractual. |
| Uso en producción y telemetría | `[FALTA INFO]` | El análisis es estático; no hay datos de frecuencia de uso ni de errores reales. |
| Demanda real de `.lct` | `[FALTA INFO]` | El backlog lo parkea por falta de oráculo fiable; lo trato como gap conocido, no como fallo oculto. |
| Auditoría de seguridad profunda | No realizada | Solo revisé superficie estática; existe `pip-audit` semanal en CI. |
| Roadmap a 6–12 meses | `[SPEC]` parcial | Solo el blueprint y el backlog; no hay compromisos de producto fuera de ellos. |

---

## 4. Mapa de módulos y flujo principal

```mermaid
flowchart LR
  GUI["GUI<br/>MainWindow + 30 diálogos"] --> APP["DesignSession / services"]
  CLI["CLI<br/>45 comandos"] --> APP
  GUI -.-> ANA["analysis"]
  GUI -.-> SYN["synthesis"]
  GUI -.-> IO["io"]
  APP --> DOM["domain"]
  APP --> SYN
  APP --> ANA
  APP --> COMP["components_std"]
  ANA --> DOM
  SYN --> DOM
  IO --> DOM
  IO --> ANA
  SYS["services/system_*<br/>diplexer/duplexer/multiplexer"] --> ANA
```

| Módulo | Responsabilidad en una frase | Cohesión |
|---|---|---|
| `domain` | Modelo canónico: especificación, circuito, proyecto, unidades, overlays. | Alta |
| `synthesis` | Familias de aproximación, transformaciones y realización de circuitos. | Alta |
| `analysis` | DTOs de S-parámetros, adaptadores ABCD/skrf, métricas derivadas, compliance, stress. | Alta |
| `components_std` | Calculadoras y modelos físicos: E-series, no ideal, microstrip, toroides, balun. | Media-alta |
| `services` | Aplicación + sistemas + diseño físico/EM + persistencia + VNA + reportes. | **Baja** |
| `io` | Formatos nativos, Touchstone, SPICE, Qucs, CSV y build sheets. | Media |
| `gui` | Shell Qt, paneles y diálogos; presentación y orquestación. | **Baja-media** |
| `cli` | Adaptador de 45 comandos; parsing, dispatch y formateo. | Media |
| `plotting` | Export estático Matplotlib/Smith. | Alta |
| `optimization` / `montecarlo` | Motores independientes de optimización y tolerancias. | Alta |
| `tuning` / `confidence` | Kernels compartidos de tuning y confianza de modelos. | Alta |

**Lectura.** La estructura de carpetas coincide con la arquitectura real en `domain`, `analysis` y `synthesis`; no es cosmética. En `services` y `gui`, en cambio, la carpeta ya no describe la responsabilidad: `services` contiene desde serialización JSON hasta modelos de cavidades, y `gui` contiene desde widgets hasta casos de uso completos de exportación y análisis.

---

## 5. Matriz funcionalidad ↔ implementación

| Funcionalidad | Dónde vive | Estado | Evidencia |
|---|---|---|---|
| Síntesis LP/HP/BP/BS y familias | `synthesis/api.py`, `synthesis/families/`, `synthesis/realize/` | **Cubierta** | `synthesis/api.py:21`; README 100–102; tests golden. |
| Análisis S11/S21/S12/S22, IL/RL/VSWR/GD/Z | `analysis/service.py`, `analysis/adapters/`, `analysis/derived.py` | **Cubierta** | `analysis/service.py:25`; `derived.py:10`. |
| Smith, plots e interacción | `gui/panels/plot_panel.py`, `analysis/smith.py`, `plotting/` | **Cubierta** | `plot_panel.py:54`; `plotting/smith_export.py`. |
| Tuning, undo/redo y retune | `gui/commands.py`, `domain/circuit_edit.py`, `services/retune.py` | **Cubierta** | `gui/commands.py:22`; `circuit_edit.py:89`. |
| Snap E-series | `components_std/snap.py`, `components_std/e_series.py` | **Cubierta** | `snap.py:118`; README 159. |
| No ideal, Q, ESR, parásitos | `components_std/nonideal.py`, `domain/circuit.py` | **Cubierta** | `nonideal.py:21`; `circuit.py:302`. |
| Monte Carlo, optimización, sensibilidad | `montecarlo/`, `optimization/`, `analysis/sensitivity.py` | **Cubierta** | `montecarlo/engine.py`; `optimization/solvers.py`; `sensitivity.py:22`. |
| Proyecto nativo | `domain/project.py`, `io/native/project_io.py` | **Cubierta** | `project.py:90`; `project_io.py:11`. |
| Touchstone, CSV, SPICE, Qucs, build sheet, PDF | `io/*`, `services/system_report.py`, `gui/report_pdf.py` | **Cubierta** | `io/touchstone/`, `io/spice/`, `io/build_sheet/`; `system_report.py:63`. |
| Importación NanoVNA y tuning VNA | `services/nanovna.py`, `services/vna_tuning.py` | **Cubierta** | `nanovna.py:18`; `vna_tuning.py:263`. |
| Diplexer, duplexer, triplexer, multiplexer | `services/diplexer.py`, `duplexer.py`, `multiplexer.py`, `system_*` | **Cubierta** | `diplexer.py:279`; `duplexer.py:123`; `multiplexer.py:142`. |
| CLI de 45 comandos | `cli/parser.py`, `cli/commands/` | **Cubierta** | `parser.py:44`; `commands/__init__.py`. |
| `.lct` import/export | Sin módulo `io/lct` | **Ausente / parkeado** | `docs/BACKLOG.md:1578`; solo hay corpus en `tests/lct_roundtrip/`. |
| Autosave / backup | Sin implementación | **Ausente / opcional** | `docs/DEVELOPMENT_BLUEPRINT.md:192`. |
| NFR-3: análisis 2048 pts en 50–200 ms | Sin benchmark | **No verificada** | `docs/DEVELOPMENT_BLUEPRINT.md:152`; no hay `tests/performance`. |
| Packaging Linux/Windows/deb/AppImage | `packaging/`, CI | **Cubierta** | `docs/packaging.md`; `.github/workflows/test.yml` jobs de aceptación. |
| i18n inglés/español | `gui/i18n.py` | **Cubierta** | `tests/unit/test_i18n.py`; catálogo escaneado contra `tr()`. |

---

## 6. Hallazgos

### 6.1 Tabla de hallazgos

| ID | Área | Sev. | Hallazgo | Evidencia | Impacto | Recomendación | Esf. |
|---|---|---|---|---|---|---|---|
| **A1** | GUI | **Alto** | `MainWindow` es una clase dios y `widgets.py` un módulo de 30 diálogos; concentran el 62 % de la GUI. | `[CÓDIGO] gui/main_window.py:247` (2.985 líneas, 137 métodos), `:473` (`_build_menus`, 339 líneas); `gui/widgets.py:239-4434` (30 `QDialog`), `DiplexerDialog` en `:4434` (41 métodos, `__init__` 387 líneas). | Cada feature toca los mismos dos archivos; conflictos, regresiones y tests difíciles de aislar. | Mantener `MainWindow` como composición; extraer controladores por feature (proyecto, exportación, mediciones, sistema) y partir `widgets.py` por dominio. | L |
| **A2** | Aplicación | **Alto** | Doble orquestación GUI/sesión vs CLI; `DesignSession` dice ser usada por ambos, pero el CLI no la usa. | `[CÓDIGO] services/session.py:194`; 0 referencias a `DesignSession` en `cli/`; solo `default_sweep_for_spec` en `cli/commands/core.py:94` y `cli/options.py:40`. `run_analyze` en `cli/commands/core.py:109-300` reimplementa síntesis, análisis, stress, armónicos, exports y compliance. | Deriva de comportamiento y doble mantenimiento del mismo caso de uso. | Definir casos de uso (`AnalyzeDesign`, `ExportDesign`, `UpdateElement`) usados por GUI y CLI; eliminar wrappers muertos de sesión. | L |
| **A3** | Duplicidad | **Alto** | Motor de transformadores duplicado y no usado por producción. | `[CÓDIGO] components_std/transformer.py:80` (`design_transformer`, 520 líneas); producción usa `components_std/balun.py:189` (`design_balun`) desde `gui/widgets.py:2768` y `cli/commands/calculators.py:244`. Sin referencias a `design_transformer` fuera de `transformer.py`, `__init__` y tests. `[SPEC] CHANGELOG.md:1226,1239` y `docs/user-manual.md:1110` describen un diseñador unificado. | Dos fuentes de verdad para vueltas/flujo/hilo; los tests validan código que el usuario no ejecuta. | Extraer `TransformerTopology` a un módulo compartido; retirar o deprecar `TransformerKind`, `TransformerDesign`, `design_transformer` y sus options; retargetear tests a `design_balun`. | M |
| **A4** | Cohesión | **Alto** | `services` es un cajón de sastre: aplicación, sistemas, diseño físico/EM, persistencia, VNA y reportes. | `[CÓDIGO] services/` 37 archivos, 8.940 líneas: `session.py` (aplicación), `diplexer.py`/`duplexer.py`/`multiplexer.py` (sistemas), `cavity.py`/`coupled_line.py`/`coupled_layout.py` (diseño), `nanovna.py` (serial), `system_project.py` (JSON), `system_report.py` (matplotlib, `:12-13`), `bands.py`/`examples.py` (catálogos). | No está claro dónde vive una feature nueva; `services` depende de casi todo y no es reutilizable como capa. | Dividir en `application/`, `systems/`, `physical/` (o mover a `synthesis`/`components_std`) y `adapters/`; añadir contratos de import-linter. | L |
| **A5** | Sistemas | **Medio** | `SystemDesign` es una unión de 4 tipos y se despacha con `isinstance` en 9 módulos. | `[CÓDIGO] services/system_rebuild.py:23`; `isinstance` en `system_rebuild.py:30,52,99`, `system_snap.py:38,47`, `system_parasitics.py:67,72`, `system_montecarlo.py:172,177,187,211,220`, `system_sensitivity.py:106,111,117,127`, `system_compare.py:38,53,59,65`, `system_report.py:137,142,155,162`, `report.py:32,34,43`, `part_application.py:204,209`. | Añadir un tipo de sistema obliga a tocar 9 módulos; una rama olvidada produce error o comportamiento inconsistente. | Introducir un protocolo/estrategia `SystemDesign` (`branches`, `with_branches`, `network`, `metrics`, `evaluate`) o un registro por tipo; migrar primero `rebuild`. | L |
| **M1** | Límites | **Medio** | La regla documentada “GUI → services/plotting solamente” no se cumple ni se enforce. | `[SPEC] docs/DEVELOPMENT_BLUEPRINT.md:346-350`; `[CÓDIGO] gui/main_window.py:41-43` importa `analysis.compliance`, `analysis.limits_eval`, `analysis.types`; `:147-158` importa `io/*`, `montecarlo`, `optimization`; `gui/widgets.py:38-49` y `:125-135` importan analysis/io/montecarlo/optimization; `:231` importa `synthesis.distributed`. `pyproject.toml:116-186` solo enforce capas bajas. | La GUI conoce motores y formatos; se salta la capa de aplicación; el blueprint deja de ser fuente de verdad. | O bien enrutar por casos de uso, o bien enmendar blueprint y contratos para permitir GUI→analysis/io en escritorio. No dejar una regla documentada e incumplida. | M |
| **M2** | Matemáticas | **Medio** | Primitivas duplicadas: `ABCD→S`, conversión dB y constante de luz. | `[CÓDIGO] services/coupled_line.py:162` (`_abcd_to_s` propio) vs `analysis/adapters/abcd_ladder.py:558` (`abcd_to_s` canónico, soporta Z desiguales); dB reimplementado en `gui/widgets.py:4257`, `io/mixed_mode_export.py:13`, `services/diplexer.py:412`, `multiplexer.py:237`, `duplexer.py:306`, `system_report.py:167`, `components_std/coax.py:174`; `_C0` en `synthesis/distributed.py:43`, `services/cavity_physical.py:22`, `services/coupled_layout.py:18`, `components_std/balun.py:35`, `microstrip.py:16`, `coax.py:15`, y literales en `abcd_ladder.py:167,309` y `io/spice/__init__.py:89,96,219,262`. | Divergencia numérica sutil; un fix no se propaga; riesgo de bugs con Z desiguales. | Usar `abcd_to_s` canónico; centralizar `db20`/`db10`; crear `constants.py` para `C0`. | S/M |
| **M3** | CLI | **Medio** | `build_parser` es una función de 1.371 líneas dentro de un módulo de 1.511 líneas, con 45 subcomandos. | `[CÓDIGO] cli/parser.py:44`; 45 `add_parser`; `[SPEC] docs/cli-architecture.md` dice que el CLI está dividido en módulos pequeños. | Conflictos de merge y navegación; cada comando nuevo engorda una sola función. | Partir `build_parser` por grupos (`core`, `systems`, `calculators`, `networks`, `analysis`) y componer; o usar especificaciones declarativas. | M |
| **M4** | CLI | **Medio** | Cinco handlers de sistemas casi clonados (~120–141 líneas cada uno). | `[CÓDIGO] cli/commands/systems.py:68,194,337,474,608`; repiten construcción de config, snap, sensibilidad, MC, export `.sNp`, build sheet y salida JSON/texto. | Cinco lugares que cambiar para una opción común; salidas inconsistentes. | Extraer un `SystemRunConfig`/`run_system` o estrategia por tipo; handlers solo mapean argparse y formatean. | M |
| **M5** | IO | **Medio** | `build_sheet` mezcla filas BOM, CSV, Markdown, HTML y variantes single/multiplexer; el shell HTML está triplicado. | `[CÓDIGO] io/build_sheet/__init__.py` 1.069 líneas; `render_build_sheet_html:572`, `render_multiplexer_build_sheet_html:835`; `<style>` en `:590`, `:855` y `services/system_report.py:100`. | Cambios de columnas/estilo tocan un archivo grande; deriva entre reportes. | Partir en `rows.py`, `csv.py`, `markdown.py`, `html.py`; helper compartido de shell/CSS. | M |
| **M6** | Dominio | **Medio** | `update_element_value` reconstruye dataclasses a mano y convierte a resistor cualquier tipo no previsto. | `[CÓDIGO] services/session.py:308-462`; fallback `else` en `:446-455` crea `IdealResistor`; `part_application.py:117-119` ya usa `dataclasses.replace`. | Campos nuevos pueden perderse; un elemento microstrip/balun editado por esta API se convertiría silenciosamente en resistor. | Usar `replace` por tipo y lanzar error explícito ante tipos no soportados; testear. | S/M |
| **M7** | Datos | **Medio** | Guardado de proyecto no atómico. | `[CÓDIGO] io/native/project_io.py:11-15` escribe directo; `services/system_project.py:198-205` igual; sin backup/autosave. | Crash o disco lleno durante el guardado puede corromper la única copia. | Escribir a temporal en el mismo directorio, `fsync` y `os.replace`; backup rotativo opcional. | S |
| **M8** | IO | **Bajo** | Ciclo de importación `io.spice` ↔ `io.spice.ltspice_asc`, resuelto con import tardío y `noqa: E402`. | `[CÓDIGO] io/spice/__init__.py:330`; `ltspice_asc.py:24` importa `SpiceExportError` del paquete. | Orden de import frágil; excepción de lint permanente. | Mover `SpiceExportError` y helpers comunes a `io/spice/errors.py` o `common.py`. | S |
| **M9** | Arranque | **Medio** | La GUI sin argumentos paga la importación de todo el CLI, plotting y servicios. | `[CÓDIGO] __main__.py:7-8` importa `HANDLERS` y `build_parser` antes de comprobar “sin args”; `cli/commands/__init__.py` importa los 5 grupos; `cli/commands/core.py:89` importa `plotting`, que importa Matplotlib en `plotting/__init__.py:3`. | Arranque más lento y carga innecesaria de dependencias. | Comprobar `arg_list` antes de importar CLI; registro lazy de handlers; parser solo para CLI. | S |
| **L1** | Dominio | **Bajo** | `domain` no es 100 % independiente: importa `analysis.types`, y la persistencia está repartida entre `domain`, `io` y `services`. | `[CÓDIGO] domain/project.py:9`; excepción permitida en `pyproject.toml:132-134`; `circuit_from_mapping` en `project.py:262-471` (210 líneas); `system_project.py` serializa en `services`. | Frontera difusa y patrón inconsistente entre proyecto simple y sistema. | Aceptar y documentar, o mover DTOs compartidos y mappings a un módulo neutral/`io/native`. Baja prioridad. | M |
| **L2** | NFR | **Bajo** | NFR-3 (50–200 ms para 2048 puntos) no está verificado. | `[SPEC] docs/DEVELOPMENT_BLUEPRINT.md:152` lo marca como “Assumption — measure in Phase 2”; `[CÓDIGO]` no hay `tests/performance` ni benchmark. | La promesa de interactividad no tiene evidencia; riesgo en hardware modesto. | Añadir benchmark reproducible y documentar resultados; no gate duro al principio. | S |

**No encontré hallazgos críticos** (bloqueantes de operación o pérdida de datos ya materializada). El riesgo de corrupción de proyecto es latente y se mitiga con M7.

---

### 6.2 Lectura de los hallazgos principales

**1. La GUI absorbió la capa de aplicación.** `MainWindow` no solo conecta widgets: también decide análisis, compliance, exportaciones, proyectos, mediciones y acciones de diseño. `widgets.py` añade 30 diálogos que llaman directamente a análisis, IO y síntesis. El problema no es el tamaño en sí, sino que **cada caso de uso vive en la GUI**, mientras el CLI lo reimplementa por su cuenta. Eso convierte a `MainWindow` en el punto de cambio obligatorio para casi cualquier feature.

**2. `DesignSession` es una fachada incompleta.** La clase se documenta como “usada por GUI y CLI” (`session.py:194`), pero el CLI no la instancia. Además, varios métodos de edición y retune (`retune`, `scale_response`, `insert_arm`, `delete_arm`, `change_arm_type`) no tienen llamadas de producción: la GUI usa `circuit_edit` o `retune` directamente. Hay dos caminos para lo mismo y uno de ellos está muerto. Esto es deuda de interfaz, no de dominio.

**3. El motor de transformadores es el caso más claro de duplicación funcional.** `transformer.py` y `balun.py` calculan vueltas, inductancia magnetizante, flujo, saturación, calibre y ajuste de ventana con fórmulas casi paralelas. La GUI y el CLI usan `design_balun`; `design_transformer` solo lo usan tests y la reexportación de `components_std`. El changelog y el manual ya describen un diseñador unificado, así que el código viejo quedó atrás. Mantenerlo duplica el coste de cualquier corrección de física o BOM.

**4. `services` creció por acumulación.** La capa nació como “application services”, pero hoy contiene síntesis de sistemas, geometría de cavidades, exportación Gerber, lectura serial de NanoVNA, serialización JSON y reportes HTML. La dirección de dependencias sigue siendo razonable (no hay ciclos ni GUI dentro de services), pero la **cohesión del paquete** es baja. El efecto práctico es que nadie sabe dónde poner una feature nueva y se multiplican los `system_*` alrededor de la unión de tipos.

**5. El sistema de sistemas es un mini-monolito.** `SystemDesign` es una unión de `DiplexerDesign | BandDiplexerDesign | DuplexerDesign | MultiplexerDesign`. Nueve módulos repiten el mismo `if isinstance(...)`. Añadir, por ejemplo, un nuevo tipo de multiplexor obliga a tocar rebuild, snap, parásitos, Monte Carlo, sensibilidad, comparación, reporte, BOM y CLI. Es el ejemplo más claro de **shotgun surgery** del proyecto.

**6. La disciplina del núcleo es alta.** No hay `TODO/FIXME/HACK` en `src`, las excepciones amplias están concentradas en la frontera GUI (34) y no en dominio/analysis/synthesis (0), y el único ciclo de imports está en el adaptador SPICE. Eso indica un equipo que cuida el código; el problema es de **fronteras de aplicación**, no de calidad de implementación.

---

### 6.3 Monolitos y límites de despliegue

| Tipo | ¿Presente? | Evidencia | Valoración |
|---|---|---|---|
| Monolito desplegable único | **Sí, intencional** | Una app PySide6, un entrypoint, packaging onedir | Correcto para una herramienta de escritorio; no hay necesidad de servicios. |
| Monolito modular de núcleo | **Sí, sano** | `domain`/`analysis`/`synthesis` + import-linter | Muy bien; es la base que no hay que tocar. |
| Monolito de controlador/presentación | **Sí, deuda** | `MainWindow` 137 métodos; `widgets.py` 30 diálogos | Es el “monolito” real del proyecto: cambios concentrados y acoplados. |
| Mini-monolito de sistemas | **Sí, deuda media** | `SystemDesign` + 9 módulos con `isinstance` | Evoluciona mal; se arregla con un protocolo/estrategia. |
| Monolito distribuido | **No** | Sin red, sin servicios remotos, JSON local | No aplica; no hay que “microservicializar” nada. |
| Microservicios prematuros | **No** | Un solo proceso y un solo deployable | Correcto; no introducirlos. |
| Fragmentación prematura | **No** | `PlotBackend` y `NetworkAnalyzer` son abstracciones pequeñas y justificadas por ADR | No penalizar; son proporcionales. |

**Conclusión de monolito.** FilterDesk es un **monolito modular ordenado en el núcleo** con una **capa de aplicación/presentación monolítica**. No hay un “big ball of mud”: hay límites claros en el dominio y límites borrosos en la periferia. La intervención correcta es extraer costuras, no reescribir ni distribuir.

---

## 7. Solapamientos y duplicidades

| Solapamiento | Evidencia | Valoración |
|---|---|---|
| Motor transformer vs balun | `components_std/transformer.py:80` vs `balun.py:189`; producción usa solo el segundo | **Duplicación real y costosa**; eliminar/deprecar el primero. |
| Orquestación análisis/export GUI vs CLI | `gui/main_window.py:1050,1713,2711-2930` vs `cli/commands/core.py:109-300` | **Duplicación de caso de uso**; unificar en aplicación. |
| Dispatch de sistemas | `SystemDesign` + `isinstance` en 9 módulos | **Dispersión**, no copia literal; unificar con protocolo/estrategia. |
| `ABCD→S` | `services/coupled_line.py:162` vs `analysis/adapters/abcd_ladder.py:558` | **Duplicación de fórmula**; usar el canónico. |
| Conversión dB y `C0` | 7+ módulos con `20*log10`/`1e-15`; 6 `_C0` + literales | **Duplicación de primitivas**; centralizar. |
| Handlers CLI de sistemas | 5 handlers de 120–141 líneas en `systems.py` | **Duplicación de flujo**; helper/estrategia común. |
| Shell HTML de build sheet/report | `io/build_sheet/__init__.py:590,855` y `services/system_report.py:100` | **Duplicación de presentación**; helper compartido. |
| Construcción de elementos | `session.py:308-462`, `project.py:262-471`, `nonideal.py`, `inductor_realization.py` | **Duplicación de mapeo**; `replace` y helpers de dominio. |
| Wrappers de edición de sesión | `session.py:248,253,619,639,644` sin llamadas de producción | **API muerta**; eliminar o usar. |

**Falsos positivos descartados** (no son duplicidad problemática):

- `compare.py`, `model_comparison.py` y `system_compare.py` comparan cosas distintas: respuesta simulada vs medida, curva de modelo vs medición, y caminos de un sistema.
- `report.py` y `system_report.py` son complementarios: metadatos vs render HTML.
- `montecarlo/` y `system_montecarlo.py` son motor vs orquestación de sistema.
- `plotting/` y `gui/panels/plot_panel.py` son export estático vs interacción.
- `diplexer.py`, `duplexer.py` y `multiplexer.py` son topologías distintas que comparten el núcleo N-port.
- `PlotBackend` y `NetworkAnalyzer` son abstracciones pequeñas y justificadas; no son “capas extra” gratuitas.

---

## 8. Riesgos

| Riesgo | Prob. | Impacto | Evidencia | Mitigación |
|---|---|---|---|---|
| Deriva de comportamiento GUI/CLI | Alta | Medio | A2: dos orquestaciones del mismo caso de uso | Casos de uso compartidos y tests de paridad. |
| Corregir física en el motor transformer muerto | Media | Alto | A3: tests validan `design_transformer`, producción usa `design_balun` | Eliminar/deprecar el motor viejo y retargetear tests. |
| Nuevo tipo de sistema olvida una rama | Alta | Medio | A5: 9 módulos con `isinstance` | Protocolo/estrategia y matriz de tests por tipo. |
| Regresión al tocar `MainWindow`/`widgets.py` | Alta | Medio | A1: 137 métodos y 30 diálogos | Extracción incremental por feature, con tests existentes como red. |
| Corrupción de proyecto al guardar | Baja | Alto | M7: escritura directa sin atomicidad | Temp + `os.replace` + backup. |
| Arranque lento por imports CLI/plotting | Media | Bajo | M9: `__main__` importa todo antes del fallback GUI | Imports lazy y registro de handlers. |
| El blueprint deja de ser confiable | Media | Medio | M1: regla GUI→services documentada e incumplida | Enmendar o enforce; no dejar ambigüedad. |
| Cancelación de análisis no cooperativa | Baja | Medio | `gui/workers.py:52-58` no chequea interrupción; `main_window.py:2947-2955` usa `terminate()` tras 500 ms | Token de cancelación/epoch y descartar resultados obsoletos; evitar `terminate` para análisis. |

---

## 9. Plan recomendado

### Ahora (1–5 días)

1. **Retirar o deprecar el motor transformer duplicado.** Extraer `TransformerTopology`, eliminar `TransformerKind`/`TransformerDesign`/`design_transformer` y retargetear tests a `design_balun`. Resultado: una sola ruta física y ~500 líneas menos.
2. **Unificar primitivas matemáticas.** Usar `abcd_to_s` canónico, centralizar `db20`/`db10` y `C0`. Resultado: una sola fuente numérica.
3. **Romper el ciclo SPICE.** Mover `SpiceExportError` a un módulo común. Resultado: grafo de imports limpio.
4. **Guardado atómico + backup.** Temp + `fsync` + `os.replace` en proyecto simple y sistema. Resultado: sin corrupción por crash.
5. **`replace` y error explícito en `update_element_value`.** Resultado: sin conversiones silenciosas a resistor ni campos perdidos.
6. **Imports lazy del CLI.** Comprobar “sin args” antes de cargar parser/handlers. Resultado: arranque GUI más rápido.

### Siguiente (2–6 semanas)

7. **Casos de uso compartidos.** `AnalyzeDesign`, `ExportDesign`, `EditElement`; GUI y CLI los consumen. Eliminar wrappers muertos de sesión. Resultado: paridad real y un solo mantenimiento.
8. **Partir `widgets.py` por feature** (sistemas, magnéticos, mediciones, calculadoras) y extraer controladores de `MainWindow` para proyecto/exportación/mediciones. Resultado: archivos de 300–800 líneas y tests aislables.
9. **Subdividir `services`** en `application/`, `systems/`, `physical/` y `adapters/`; añadir contratos de import-linter. Resultado: límites explícitos y navegabilidad.
10. **Protocolo/estrategia `SystemDesign`.** Migrar primero `rebuild` y luego snap/parásitos/MC/sensibilidad/reportes; consolidar handlers CLI de sistemas. Resultado: añadir un tipo toca 1–2 módulos.

### Después (1–3 meses)

11. **Partir `build_sheet`** en filas/CSV/Markdown/HTML y compartir el shell HTML con `system_report`. Resultado: reportes mantenibles.
12. **Partir `cli/parser.py`** por grupos de comandos. Resultado: parser navegable.
13. **Benchmark NFR-3** y, si se quiere, autosave/backup. Resultado: rendimiento verificado y mayor resiliencia.
14. **i18n**: mantener el diccionario actual (está bien testeado) o migrar a gettext/Qt `.ts` solo si se añaden más idiomas. No es urgente.

### Qué NO tocar

- **El núcleo `domain`/`analysis`/`synthesis`.** Es lo más sano del proyecto; los refactors deben preservar sus contratos.
- **La suite de tests y los contratos de import-linter.** Se extienden, no se debilitan.
- **El monolito desplegable único.** No hay necesidad de microservicios, CQRS ni DDD ceremonial.
- **Los dataclasses y ADR-008.** Están justificados; no migrar a Pydantic por moda.
- **El split PySide6/PyQtGraph/Matplotlib.** Es proporcional y está respaldado por ADR.
- **El pipeline de packaging/release.** Funciona y tiene aceptación en máquina limpia.
- **No hacer un big-bang de GUI.** Extraer por feature, empezando por exportación/proyecto, que son bloques autocontenidos.

---

## 10. Preguntas abiertas

1. ¿El equipo es una sola persona o varias? Determina si conviene invertir en splitting de GUI ahora o después.
2. ¿`components_std/transformer.py` es API pública para alguien, o es legado eliminable? Si hay consumidores externos, deprecar antes de borrar.
3. ¿GUI y CLI deben garantizar paridad exacta de resultados? Si sí, los casos de uso compartidos son obligatorios.
4. ¿Hay planes de una web/API o el producto seguirá siendo solo escritorio? Cambia el coste/beneficio de separar la GUI.
5. ¿`.lct` sigue en el roadmap o se cierra definitivamente como no-go? Si se cierra, actualizar FR-I4 del blueprint.
6. ¿Hay un presupuesto de rendimiento y equipos objetivo para NFR-3? Sin eso, no se puede validar la promesa de interacción.
7. ¿Se prevén nuevos tipos de sistema (otra topología, más bandas) en 6–12 meses? Justifica priorizar el protocolo `SystemDesign`.
8. ¿Aceptas deprecaciones de API interna (`design_transformer`, wrappers de sesión) sin compatibilidad? Si no, define un plan de deprecación.

---

## Cierre

FilterDesk no necesita una reescritura. Necesita **tres movimientos quirúrgicos**: (1) eliminar el motor transformer duplicado, (2) unificar la orquestación GUI/CLI en casos de uso, y (3) partir `MainWindow`/`widgets.py` por feature. Con eso se reduce la superficie de cambio, desaparece la duplicación más peligrosa y el núcleo —que ya está bien— queda intacto. El proyecto tiene una base técnica y de pruebas muy por encima de la media para su tamaño; la deuda está concentrada en la periferia y es abordable de forma incremental.

**El análisis se realizó sin modificar código fuente; este informe es el único documento añadido.**
