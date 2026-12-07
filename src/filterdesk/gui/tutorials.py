"""In-app guided tutorials (English/Spanish)."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from filterdesk.domain.specs import FilterSpec
from filterdesk.gui.i18n import Language, current_language, tr
from filterdesk.services.bands import BandKind, band_preset_spec, find_band
from filterdesk.services.build_guides import (
    GUIDE_2M_DIPLEXER,
    GUIDE_20M_BPF,
    GUIDE_40M_BPF,
    GUIDE_40M_LPF,
)


@dataclass(frozen=True, slots=True)
class Tutorial:
    title: str
    title_es: str
    html: str
    html_es: str
    commands: tuple[str, ...] = ()
    example: str | None = None


@dataclass(frozen=True, slots=True)
class BuildGuide:
    """A ham-oriented construction guide with an optional action."""

    title: str
    title_es: str
    html: str
    html_es: str
    commands: tuple[str, ...] = ()
    example: str | None = None
    spec: FilterSpec | None = None
    tool: str | None = None


TUTORIALS: tuple[Tutorial, ...] = (
    Tutorial(
        title="Receiver preselector (40 m)",
        title_es="Preselector de recepción (40 m)",
        html="""
<h2>Receiver preselector (40 m)</h2>
<p>Design a band-pass preselector for the 40 m amateur band.</p>
<ol>
<li>Open <b>Design → Band filter wizard…</b>.</li>
<li>Choose <b>Guided design</b>, band <b>40 m</b> and kind <b>Band-pass</b>.</li>
<li>Set insertion loss and rejection, then inspect the candidate-order table.</li>
<li>Apply the lowest order that meets the requirements.</li>
<li>Check the <b>Magnitude</b> plot and the component table.</li>
<li>Export a build sheet, assign real parts, or compare a measured
<b>File → Import → Touchstone…</b> capture.</li>
</ol>
<p><b>Check:</b> passband insertion loss, input return loss, and rejection
outside 7.0–7.3 MHz. The ideal LC result is a starting point; verify with a VNA.</p>
""",
        html_es="""
<h2>Preselector de recepción (40 m)</h2>
<p>Diseñar un preselector pasa-banda para la banda de 40 m.</p>
<ol>
<li>Abrir <b>Design → Band filter wizard…</b>.</li>
<li>Elegir <b>Guided design</b>, banda <b>40 m</b> y tipo <b>Band-pass</b>.</li>
<li>Definir pérdida de inserción y rechazo, y revisar la tabla de órdenes.</li>
<li>Aplicar el menor orden que cumpla los requisitos.</li>
<li>Revisar el gráfico <b>Magnitude</b> y la tabla de componentes.</li>
<li>Exportar la hoja de montaje, asignar partes reales o comparar una captura
medida con <b>File → Import → Touchstone…</b>.</li>
</ol>
<p><b>Verificar:</b> pérdida en la banda de paso, adaptación de entrada y rechazo
fuera de 7,0–7,3 MHz. El resultado LC ideal es un punto de partida; validar con VNA.</p>
""",
        commands=(
            "filterdesk analyze --band 40m --band-kind bpf "
            "--export-build-sheet rx40m.md",
        ),
        example="rx40m",
    ),
    Tutorial(
        title="100 W transmitter low-pass (80 m)",
        title_es="Paso-bajo de transmisión 100 W (80 m)",
        html="""
<h2>100 W transmitter low-pass (80 m)</h2>
<p>Design a transmit low-pass filter and inspect harmonic and voltage/current
stresses.</p>
<ol>
<li>Open <b>Design → Band filter wizard…</b> and choose
<b>Quick preset</b> with kind <b>Transmit LPF</b> for <b>80 m</b>.</li>
<li>Apply the design and set <b>TX Power</b> to 100 W.</li>
<li>Open the <b>Harmonics</b> dock and check 2f/3f suppression.</li>
<li>Inspect <b>Vpk/Ipk</b> in the component table and the status-bar worst case.</li>
<li>Export the build sheet and verify the assumptions.</li>
</ol>
<p><b>Check:</b> harmonic rejection, capacitor voltage ratings and inductor
current ratings. The stress model is linear and frequency-domain; it is not a
thermal or saturation validation.</p>
""",
        html_es="""
<h2>Paso-bajo de transmisión 100 W (80 m)</h2>
<p>Diseñar un paso-bajo de transmisión e inspeccionar armónicos y
tensiones/corrientes.</p>
<ol>
<li>Abrir <b>Design → Band filter wizard…</b> y elegir
<b>Quick preset</b> con tipo <b>Transmit LPF</b> para <b>80 m</b>.</li>
<li>Aplicar el diseño y poner <b>TX Power</b> en 100 W.</li>
<li>Abrir el dock <b>Harmonics</b> y revisar la supresión de 2f/3f.</li>
<li>Revisar <b>Vpk/Ipk</b> en la tabla de componentes y el peor caso en la
barra de estado.</li>
<li>Exportar la hoja de montaje y verificar los supuestos.</li>
</ol>
<p><b>Verificar:</b> rechazo de armónicos, tensión de capacitores y corriente de
inductores. El modelo de estrés es lineal y en frecuencia; no valida térmica ni
saturación.</p>
""",
        commands=(
            "filterdesk analyze --band 80m --band-kind lpf --power 100 "
            "--harmonics --export-build-sheet tx80m.md",
        ),
        example="tx80m",
    ),
    Tutorial(
        title="2 m diplexer and VNA comparison",
        title_es="Diplexer de 2 m y comparación con VNA",
        html="""
<h2>2 m diplexer and VNA comparison</h2>
<p>Split a 2 m antenna between a low and a high sub-band.</p>
<ol>
<li>Open <b>Tools → Diplexer / multiplexer designer…</b> and choose
<b>LPF + HPF</b>.</li>
<li>Set the low/high cutoffs and a sweep covering both bands.</li>
<li>Design and inspect the metrics, <b>Magnitude</b> plot and branch schematics.</li>
<li>Try an <b>E-series snap</b> and <b>Parasitics…</b>; check whether the metrics
still meet the requirement.</li>
<li>Export the <b>.s3p</b>, build sheet and HTML/PDF report.</li>
<li>Use <b>Compare measurements…</b> with two-port VNA captures: common→low and
common→high, terminating the unused port in 50 Ω.</li>
</ol>
<p><b>Check:</b> insertion loss and return loss in each band, out-of-band
rejection and crossover. The 2-port comparison is not a true N-port VNA measurement.</p>
""",
        html_es="""
<h2>Diplexer de 2 m y comparación con VNA</h2>
<p>Dividir una antena de 2 m entre una sub-banda baja y una alta.</p>
<ol>
<li>Abrir <b>Tools → Diplexer / multiplexer designer…</b> y elegir
<b>LPF + HPF</b>.</li>
<li>Definir los cortes y un barrido que cubra ambas bandas.</li>
<li>Diseñar y revisar métricas, gráfico <b>Magnitude</b> y esquemáticos por rama.</li>
<li>Probar <b>E-series snap</b> y <b>Parasitics…</b>; verificar que las métricas
sigan cumpliendo el requisito.</li>
<li>Exportar el <b>.s3p</b>, la hoja de montaje y el informe HTML/PDF.</li>
<li>Usar <b>Compare measurements…</b> con capturas de VNA de 2 puertos:
común→baja y común→alta, terminando el puerto no usado en 50 Ω.</li>
</ol>
<p><b>Verificar:</b> pérdida y adaptación en cada banda, rechazo fuera de banda y
cruce. La comparación de 2 puertos no es una medición de VNA de N puertos.</p>
""",
        commands=(
            "filterdesk diplexer --low-cutoff 144M --high-cutoff 148M "
            "--order 5 --ripple 0.1 --f-start 100M --f-stop 200M "
            "--output diplexer.s3p --export-build-sheet diplexer_bom.md",
        ),
        example="diplexer2m",
    ),
)


def _tx_lpf_guide(
    band_name: str,
    *,
    example: str | None = None,
) -> BuildGuide:
    band = find_band(band_name)
    low_mhz = band.low_hz / 1e6
    high_mhz = band.high_hz / 1e6
    low_es = f"{low_mhz:.2f}".replace(".", ",")
    high_es = f"{high_mhz:.2f}".replace(".", ",")
    band_key = band_name.replace(" ", "")
    return BuildGuide(
        title=f"{band_name} transmitter low-pass",
        title_es=f"Paso-bajo de transmisión {band_name}",
        spec=band_preset_spec(band, BandKind.LPF),
        example=example,
        html=f"""
<h2>{band_name} transmitter low-pass</h2>
<p>Design and build a low-pass filter for a {band_name} transmitter or QRP
rig ({low_mhz:.2f}–{high_mhz:.2f} MHz).</p>
<ol>
<li>Press <b>Load specification</b> to fill the design panel with a
Chebyshev-I LPF and synthesize it.</li>
<li>Set <b>TX Power</b> to the actual carrier power (for example 5 W or
100 W).</li>
<li>Open the <b>Harmonics</b> dock and check 2f/3f rejection.</li>
<li>Inspect <b>Vpk/Ipk</b> and choose capacitor voltage and inductor current
ratings with margin.</li>
<li>Snap to <b>E24/E48</b>, inspect the degradation, then export the
<b>build sheet/BOM</b>.</li>
<li>Wind the toroids, keep the input/output apart, and measure S21/S11 with a
VNA before connecting a transmitter.</li>
</ol>
<p><b>Check:</b> harmonic rejection, capacitor voltage, core saturation and
power dissipation. The model is linear and frequency-domain; it does not
validate thermal rise or saturation.</p>
""",
        html_es=f"""
<h2>Paso-bajo de transmisión {band_name}</h2>
<p>Diseñar y construir un filtro pasa-bajos para un transmisor o equipo QRP
de {band_name} ({low_es}–{high_es} MHz).</p>
<ol>
<li>Pulsar <b>Cargar especificación</b> para completar el panel con un LPF
Chebyshev-I y sintetizarlo.</li>
<li>Poner <b>TX Power</b> en la potencia real de portadora (por ejemplo 5 W o
100 W).</li>
<li>Abrir el dock <b>Harmonics</b> y revisar el rechazo de 2f/3f.</li>
<li>Revisar <b>Vpk/Ipk</b> y elegir tensión de capacitores y corriente de
inductores con margen.</li>
<li>Ajustar a <b>E24/E48</b>, revisar la degradación y exportar la
<b>hoja de montaje/BOM</b>.</li>
<li>Bobinar los toroides, separar entrada y salida, y medir S21/S11 con VNA
antes de conectar un transmisor.</li>
</ol>
<p><b>Verificar:</b> rechazo de armónicos, tensión de capacitores, saturación
del núcleo y disipación. El modelo es lineal y en frecuencia; no valida
térmica ni saturación.</p>
""",
        commands=(
            f"filterdesk analyze --band {band_key} --band-kind lpf "
            f"--power 100 --harmonics --export-build-sheet tx{band_key}.md",
        ),
    )


def _rx_bpf_guide(band_name: str) -> BuildGuide:
    band = find_band(band_name)
    low_mhz = band.low_hz / 1e6
    high_mhz = band.high_hz / 1e6
    low_es = f"{low_mhz:.2f}".replace(".", ",")
    high_es = f"{high_mhz:.2f}".replace(".", ",")
    band_key = band_name.replace(" ", "")
    return BuildGuide(
        title=f"{band_name} receiver preselector",
        title_es=f"Preselector de recepción {band_name}",
        spec=band_preset_spec(band, BandKind.BPF),
        html=f"""
<h2>{band_name} receiver preselector</h2>
<p>Build a band-pass preselector for the {band_name} amateur band
({low_mhz:.2f}–{high_mhz:.2f} MHz).</p>
<ol>
<li>Press <b>Load specification</b> for a Chebyshev-I BPF.</li>
<li>Check passband insertion loss and input return loss in the
<b>Magnitude</b> plot.</li>
<li>Snap to E24/E48 and prefer low-loss toroids or air-core coils.</li>
<li>Export the <b>build sheet/BOM</b> and note the expected rejection outside
the band.</li>
<li>Measure S21/S11 with the VNA and compare against the simulated curve.</li>
</ol>
<p><b>Check:</b> passband loss, return loss and rejection outside
{low_mhz:.2f}–{high_mhz:.2f} MHz. A preselector should not overload the
receiver front end.</p>
""",
        html_es=f"""
<h2>Preselector de recepción {band_name}</h2>
<p>Construir un preselector pasa-banda para la banda de {band_name}
({low_es}–{high_es} MHz).</p>
<ol>
<li>Pulsar <b>Cargar especificación</b> para un BPF Chebyshev-I.</li>
<li>Revisar pérdida en la banda de paso y adaptación de entrada en el gráfico
<b>Magnitude</b>.</li>
<li>Ajustar a E24/E48 y preferir toroides de bajas pérdidas o bobinas de
aire.</li>
<li>Exportar la <b>hoja de montaje/BOM</b> y anotar el rechazo esperado fuera
de banda.</li>
<li>Medir S21/S11 con el VNA y comparar con la curva simulada.</li>
</ol>
<p><b>Verificar:</b> pérdida en banda, adaptación y rechazo fuera de
{low_es}–{high_es} MHz. Un preselector no debe sobrecargar la entrada del
receptor.</p>
""",
        commands=(
            f"filterdesk analyze --band {band_key} --band-kind bpf "
            f"--export-build-sheet rx{band_key}.md",
        ),
    )


BUILD_GUIDES: tuple[BuildGuide, ...] = (
    _tx_lpf_guide("80 m", example="tx80m"),
    BuildGuide(
        title=GUIDE_40M_LPF.title,
        title_es=GUIDE_40M_LPF.title_es,
        spec=band_preset_spec(find_band("40 m"), BandKind.LPF),
        html="""
<h2>40 m transmitter low-pass</h2>
<p>Design and build a low-pass filter for a 40 m transmitter or QRP rig.</p>
<ol>
<li>Press <b>Load specification</b> to fill the design panel with a
Chebyshev-I 40 m LPF and synthesize it.</li>
<li>Set <b>TX Power</b> to your actual carrier power (for example 5 W or
100 W).</li>
<li>Open the <b>Harmonics</b> dock and check 2f/3f rejection.</li>
<li>Inspect <b>Vpk/Ipk</b> in the component table; choose capacitor voltage and
inductor current ratings with margin.</li>
<li>Snap to <b>E24/E48</b>, inspect the degradation, then export the
<b>build sheet/BOM</b>.</li>
<li>Wind the toroids, keep the input/output apart, and measure S21/S11 with a
VNA before connecting a transmitter.</li>
</ol>
<p><b>Check:</b> harmonic rejection, capacitor voltage, core saturation and
power dissipation. The model is linear and frequency-domain; it does not
validate thermal rise or saturation.</p>
""",
        html_es="""
<h2>Paso-bajo de transmisión 40 m</h2>
<p>Diseñar y construir un filtro pasa-bajos para un transmisor o equipo QRP de
40 m.</p>
<ol>
<li>Pulsar <b>Cargar especificación</b> para completar el panel con un LPF
Chebyshev-I de 40 m y sintetizarlo.</li>
<li>Poner <b>TX Power</b> en la potencia real de portadora (por ejemplo 5 W o
100 W).</li>
<li>Abrir el dock <b>Harmonics</b> y revisar el rechazo de 2f/3f.</li>
<li>Revisar <b>Vpk/Ipk</b> en la tabla de componentes; elegir tensión de
capacitores y corriente de inductores con margen.</li>
<li>Ajustar a <b>E24/E48</b>, revisar la degradación y exportar la
<b>hoja de montaje/BOM</b>.</li>
<li>Bobinar los toroides, separar entrada y salida, y medir S21/S11 con VNA
antes de conectar un transmisor.</li>
</ol>
<p><b>Verificar:</b> rechazo de armónicos, tensión de capacitores, saturación
del núcleo y disipación. El modelo es lineal y en frecuencia; no valida
térmica ni saturación.</p>
""",
        commands=(
            "filterdesk analyze --band 40m --band-kind lpf --power 100 "
            "--harmonics --export-build-sheet tx40m.md",
        ),
    ),
    _tx_lpf_guide("20 m"),
    _tx_lpf_guide("10 m"),
    _tx_lpf_guide("6 m"),
    _tx_lpf_guide("2 m"),
    _tx_lpf_guide("70 cm"),
    _rx_bpf_guide("80 m"),
    BuildGuide(
        title=GUIDE_40M_BPF.title,
        title_es=GUIDE_40M_BPF.title_es,
        spec=band_preset_spec(find_band("40 m"), BandKind.BPF),
        example="rx40m",
        html="""
<h2>40 m receiver preselector</h2>
<p>Build a band-pass preselector for the 40 m amateur band.</p>
<ol>
<li>Press <b>Load specification</b> for a 7.0–7.3 MHz Chebyshev-I BPF, or
<b>Open example</b> to inspect the complete project.</li>
<li>Check passband insertion loss and input return loss in the
<b>Magnitude</b> plot.</li>
<li>Snap to E24/E48; air-core or low-loss toroids are preferable in a
preselector.</li>
<li>Export the <b>build sheet/BOM</b> and note the expected rejection outside
the band.</li>
<li>Measure S21/S11 with the VNA and compare against the simulated curve.</li>
</ol>
<p><b>Check:</b> passband loss, return loss and rejection outside 7.0–7.3 MHz.
Keep the filter away from strong local transmitters when measuring.</p>
""",
        html_es="""
<h2>Preselector de recepción 40 m</h2>
<p>Construir un preselector pasa-banda para la banda de 40 m.</p>
<ol>
<li>Pulsar <b>Cargar especificación</b> para un BPF Chebyshev-I de
7,0–7,3 MHz, o <b>Abrir ejemplo</b> para ver el proyecto completo.</li>
<li>Revisar pérdida en la banda de paso y adaptación de entrada en el gráfico
<b>Magnitude</b>.</li>
<li>Ajustar a E24/E48; en un preselector conviene usar aire o toroides de
bajas pérdidas.</li>
<li>Exportar la <b>hoja de montaje/BOM</b> y anotar el rechazo esperado fuera
de banda.</li>
<li>Medir S21/S11 con el VNA y comparar con la curva simulada.</li>
</ol>
<p><b>Verificar:</b> pérdida en banda, adaptación y rechazo fuera de
7,0–7,3 MHz. Mantener el filtro alejado de transmisores locales fuertes al
medir.</p>
""",
        commands=(
            "filterdesk analyze --band 40m --band-kind bpf "
            "--export-build-sheet rx40m.md",
        ),
    ),
    BuildGuide(
        title=GUIDE_20M_BPF.title,
        title_es=GUIDE_20M_BPF.title_es,
        spec=band_preset_spec(find_band("20 m"), BandKind.BPF),
        html="""
<h2>20 m receiver preselector</h2>
<p>Build a band-pass preselector for the 20 m amateur band.</p>
<ol>
<li>Press <b>Load specification</b> for a 14.0–14.35 MHz Chebyshev-I BPF.</li>
<li>Check passband insertion loss and input return loss in the
<b>Magnitude</b> plot.</li>
<li>Snap to E24/E48 and prefer low-loss toroids or air-core coils.</li>
<li>Export the <b>build sheet/BOM</b> and note the expected rejection outside
the band.</li>
<li>Measure S21/S11 with the VNA and compare against the simulated curve.</li>
</ol>
<p><b>Check:</b> passband loss, return loss and rejection outside
14.0–14.35 MHz. A preselector should not overload the receiver front end.</p>
""",
        html_es="""
<h2>Preselector de recepción 20 m</h2>
<p>Construir un preselector pasa-banda para la banda de 20 m.</p>
<ol>
<li>Pulsar <b>Cargar especificación</b> para un BPF Chebyshev-I de
14,0–14,35 MHz.</li>
<li>Revisar pérdida en la banda de paso y adaptación de entrada en el gráfico
<b>Magnitude</b>.</li>
<li>Ajustar a E24/E48 y preferir toroides de bajas pérdidas o bobinas de
aire.</li>
<li>Exportar la <b>hoja de montaje/BOM</b> y anotar el rechazo esperado fuera
de banda.</li>
<li>Medir S21/S11 con el VNA y comparar con la curva simulada.</li>
</ol>
<p><b>Verificar:</b> pérdida en banda, adaptación y rechazo fuera de
14,0–14,35 MHz. Un preselector no debe sobrecargar la entrada del
receptor.</p>
""",
        commands=(
            "filterdesk analyze --band 20m --band-kind bpf "
            "--export-build-sheet rx20m.md",
        ),
    ),
    _rx_bpf_guide("10 m"),
    _rx_bpf_guide("6 m"),
    BuildGuide(
        title=GUIDE_2M_DIPLEXER.title,
        title_es=GUIDE_2M_DIPLEXER.title_es,
        example="diplexer2m",
        tool="diplexer",
        html="""
<h2>2 m LPF + HPF diplexer</h2>
<p>Split a 2 m antenna between a low and a high sub-band.</p>
<ol>
<li>Press <b>Open tool</b> for the diplexer designer or <b>Open example</b>
to inspect the bundled 144/148 MHz project.</li>
<li>Choose <b>LPF + HPF</b>, set the cutoffs and design both branches.</li>
<li>Check insertion loss, return loss, isolation and crossover in the
<b>Magnitude</b> plot and metrics table.</li>
<li>Export the <b>.s3p</b> and the combined build sheet/BOM.</li>
<li>Measure common→low and common→high with the VNA, terminating the unused
port in 50 Ω.</li>
</ol>
<p><b>Check:</b> branch insertion loss/return loss, isolation and crossover.
The 2-port VNA comparison is not a true 3-port measurement.</p>
""",
        html_es="""
<h2>Diplexer LPF + HPF de 2 m</h2>
<p>Dividir una antena de 2 m entre una sub-banda baja y una alta.</p>
<ol>
<li>Pulsar <b>Abrir herramienta</b> para el diseñador de diplexores o
<b>Abrir ejemplo</b> para ver el proyecto 144/148 MHz incluido.</li>
<li>Elegir <b>LPF + HPF</b>, definir los cortes y diseñar ambas ramas.</li>
<li>Revisar pérdida de inserción, adaptación, aislamiento y cruce en el gráfico
<b>Magnitude</b> y la tabla de métricas.</li>
<li>Exportar el <b>.s3p</b> y la hoja de montaje/BOM combinada.</li>
<li>Medir común→baja y común→alta con el VNA, terminando el puerto no usado en
50 Ω.</li>
</ol>
<p><b>Verificar:</b> pérdida/adaptación por rama, aislamiento y cruce. La
comparación de 2 puertos no es una medición real de 3 puertos.</p>
""",
        commands=(
            "filterdesk diplexer --low-cutoff 144M --high-cutoff 148M "
            "--order 5 --ripple 0.1 --f-start 100M --f-stop 200M "
            "--output diplexer.s3p --export-build-sheet diplexer_bom.md",
        ),
    ),
    BuildGuide(
        title="1:1 choke / 1:4 balun",
        title_es="Choke 1:1 / balun 1:4",
        tool="transformer",
        html="""
<h2>1:1 choke / 1:4 balun</h2>
<p>Use the transformer tool for a common-mode choke or a 1:4 balun.</p>
<ol>
<li>Open <b>Tools → Transformer / balun / unun…</b>.</li>
<li>Choose <b>1:1 choke</b>, <b>1:4 Ruthroff</b> or <b>1:4 Guanella</b>
depending on the feed line and antenna.</li>
<li>Select the core, wire gauge and winding option; inspect DCR, leakage,
core loss and common-mode impedance.</li>
<li>Wind the transformer, keep the leads short and measure the differential
S11/S21 and the common-mode choke impedance.</li>
<li>For a 1:1 choke, verify that the differential path is transparent and the
common-mode impedance is high at the operating frequency.</li>
</ol>
<p><b>Check:</b> core saturation, wire current, DCR, leakage and
common-mode impedance. The model is first-order; verify with a VNA and a
dummy load before connecting an antenna.</p>
""",
        html_es="""
<h2>Choke 1:1 / balun 1:4</h2>
<p>Usar la herramienta de transformadores para un choke de modo común o un
balun 1:4.</p>
<ol>
<li>Abrir <b>Tools → Transformer / balun / unun…</b>.</li>
<li>Elegir <b>choke 1:1</b>, <b>Ruthroff 1:4</b> o <b>Guanella 1:4</b> según
la línea y la antena.</li>
<li>Seleccionar núcleo, calibre y opción de bobinado; revisar DCR, fuga,
pérdida en el núcleo e impedancia de modo común.</li>
<li>Bobinar, mantener cortos los terminales y medir S11/S21 diferencial y la
impedancia de modo común.</li>
<li>Para un choke 1:1, verificar que el camino diferencial sea transparente y
que la impedancia de modo común sea alta en la frecuencia de uso.</li>
</ol>
<p><b>Verificar:</b> saturación, corriente del alambre, DCR, fuga e impedancia
de modo común. El modelo es de primer orden; validar con VNA y carga
artificial antes de conectar la antena.</p>
""",
    ),
    BuildGuide(
        title="2 m / 70 cm coax stub notch",
        title_es="Notch de stub de coaxil 2 m / 70 cm",
        tool="coax_stub",
        html="""
<h2>2 m / 70 cm coax stub notch</h2>
<p>Use a coaxial stub to notch a strong signal near a receiver or
transverter.</p>
<ol>
<li>Open <b>Tools → Coaxial stub notch…</b>.</li>
<li>Choose the cable type or enter its velocity factor and Z0.</li>
<li>Enter the notch frequency; start with the calculated length.</li>
<li>Cut the stub a little long, install the connector, and trim while
measuring S21/S11 with the VNA.</li>
<li>For a shorted stub use a good ground connection; for an open stub keep
the end clean and sealed.</li>
</ol>
<p><b>Check:</b> notch depth and frequency, connector loss and
waterproofing. The calculator is a first-order TEM model; the real cable
velocity factor and connector length dominate the final trim.</p>
""",
        html_es="""
<h2>Notch de stub de coaxil 2 m / 70 cm</h2>
<p>Usar un stub de coaxil para rechazar una señal fuerte cerca de un receptor
o transvertidor.</p>
<ol>
<li>Abrir <b>Tools → Coaxial stub notch…</b>.</li>
<li>Elegir el tipo de cable o ingresar su factor de velocidad y Z0.</li>
<li>Ingresar la frecuencia de notch; empezar con la longitud calculada.</li>
<li>Cortar el stub un poco más largo, colocar el conector y recortar midiendo
S21/S11 con el VNA.</li>
<li>Para un stub cortocircuitado usar una buena masa; para uno abierto,
mantener el extremo limpio y sellado.</li>
</ol>
<p><b>Verificar:</b> profundidad y frecuencia del notch, pérdida de conectores
e impermeabilidad. El cálculo es TEM de primer orden; el factor de velocidad
real y los conectores dominan el ajuste final.</p>
""",
    ),
)


class TutorialDialog(QDialog):
    """Guided tutorials and ham-oriented build guides."""

    example_requested = Signal(str)
    spec_requested = Signal(object)
    tool_requested = Signal(str)
    build_sheet_requested = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial_section: str = "tutorials",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Tutorials"))
        self.setMinimumSize(900, 600)
        self._language = current_language()
        self._section = QComboBox()
        self._section.addItem(tr("Tutorials"), "tutorials")
        self._section.addItem(tr("Build guides"), "guides")
        index = self._section.findData(initial_section)
        if index >= 0:
            self._section.setCurrentIndex(index)
        self._choose_label = QLabel(tr("Choose a tutorial"))
        self._list = QListWidget()
        self._list.setFixedWidth(260)
        self._browser = QTextBrowser()
        self._browser.setOpenExternalLinks(False)
        self._status = QLabel("")
        self._status.setWordWrap(True)
        left = QVBoxLayout()
        left.addWidget(self._section)
        left.addWidget(self._choose_label)
        left.addWidget(self._list, 1)
        right = QVBoxLayout()
        right.addWidget(self._browser, 1)
        right.addWidget(self._status)
        body = QHBoxLayout()
        body.addLayout(left)
        body.addLayout(right, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        copy_button = buttons.addButton(
            tr("Copy commands"), QDialogButtonBox.ButtonRole.ActionRole
        )
        copy_button.clicked.connect(self._copy_commands)
        self._open_button = buttons.addButton(
            tr("Open example"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self._open_button.setToolTip(tr("Open the example project for this tutorial."))
        self._open_button.clicked.connect(self._open_example)
        self._load_button = buttons.addButton(
            tr("Load specification"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self._load_button.setToolTip(
            tr("Load this guide's specification into the design panel.")
        )
        self._load_button.clicked.connect(self._load_spec)
        self._tool_button = buttons.addButton(
            tr("Open tool"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self._tool_button.setToolTip(tr("Open the tool used by this guide."))
        self._tool_button.clicked.connect(self._open_tool)
        self._build_button = buttons.addButton(
            tr("Build sheet…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self._build_button.setToolTip(
            tr("Export the current design's build sheet/BOM.")
        )
        self._build_button.clicked.connect(self._build_sheet)
        layout = QVBoxLayout(self)
        layout.addLayout(body, 1)
        layout.addWidget(buttons)
        self._section.currentIndexChanged.connect(self._reload)
        self._list.currentRowChanged.connect(self._show)
        self._reload()

    def _items(self) -> tuple[Tutorial | BuildGuide, ...]:
        if self._section.currentData() == "guides":
            return BUILD_GUIDES
        return TUTORIALS

    def _current(self) -> Tutorial | BuildGuide | None:
        row = self._list.currentRow()
        items = self._items()
        if 0 <= row < len(items):
            return items[row]
        return None

    def _title(self, item: Tutorial | BuildGuide) -> str:
        return item.title_es if self._language is Language.ES else item.title

    def _html(self, item: Tutorial | BuildGuide) -> str:
        return item.html_es if self._language is Language.ES else item.html

    def _reload(self) -> None:
        guides = self._section.currentData() == "guides"
        self._choose_label.setText(
            tr("Choose a build guide") if guides else tr("Choose a tutorial")
        )
        self._list.blockSignals(True)
        self._list.clear()
        for item in self._items():
            self._list.addItem(self._title(item))
        self._list.blockSignals(False)
        if self._list.count():
            self._list.setCurrentRow(0)
        self._show(0)

    def _show(self, row: int) -> None:
        items = self._items()
        if not 0 <= row < len(items):
            return
        item = items[row]
        self._browser.setHtml(self._html(item))
        self._status.setText("")
        self._open_button.setVisible(item.example is not None)
        self._load_button.setVisible(
            isinstance(item, BuildGuide) and item.spec is not None
        )
        self._tool_button.setVisible(
            isinstance(item, BuildGuide) and item.tool is not None
        )
        self._build_button.setEnabled(
            item.example is not None
            or (isinstance(item, BuildGuide) and item.spec is not None)
        )

    def _open_example(self) -> None:
        item = self._current()
        if item is None or item.example is None:
            return
        self.accept()
        self.example_requested.emit(item.example)

    def _load_spec(self) -> None:
        item = self._current()
        if not isinstance(item, BuildGuide) or item.spec is None:
            return
        self.accept()
        self.spec_requested.emit(item.spec)

    def _open_tool(self) -> None:
        item = self._current()
        if not isinstance(item, BuildGuide) or item.tool is None:
            return
        self.accept()
        self.tool_requested.emit(item.tool)

    def _build_sheet(self) -> None:
        item = self._current()
        if item is None:
            return
        if item.example is None and not (
            isinstance(item, BuildGuide) and item.spec is not None
        ):
            return
        self.accept()
        self.build_sheet_requested.emit()

    def _copy_commands(self) -> None:
        item = self._current()
        if item is None:
            return
        if not item.commands:
            self._status.setText(tr("No commands for this tutorial."))
            return
        QApplication.clipboard().setText("\n".join(item.commands))
        self._status.setText(tr("Copied tutorial commands."))


__all__ = [
    "BUILD_GUIDES",
    "BuildGuide",
    "TUTORIALS",
    "Tutorial",
    "TutorialDialog",
]
