# Perfiles magnéticos medidos de Frenchman Flat

## Pregunta y fuente

Este caso presenta los perfiles terrestres publicados por USGS y comprueba si sus canales magnéticos son coherentes a la precisión que conserva el archivo. La pregunta inmediata es: **¿coinciden el campo total observado, el campo de la estación base y el canal observado menos base informado por USGS, y qué variación espacial se midió a lo largo de cada perfil?** El caso no afirma que una anomalía identifique un único cuerpo ni un límite geológico único.

La fuente es Phillips, Burton, Curry-Elrod y Drellack (2014), [USGS Open-File Report 2014-1187](https://doi.org/10.3133/ofr20141187), con el [archivo oficial de líneas](https://pubs.usgs.gov/of/2014/1187/downloads/FF_Mag_858_lines.xyz). El original tiene 161.769.397 bytes y SHA-256 `637379fb0dbcdc51a2e93de0d4d6b3684c148069d9d2f00834f9a092961f25e6`. Los datos USGS se reutilizan con atribución de dominio público, conforme a la [guía de reutilización USGS](https://www.usgs.gov/faqs/do-i-have-permission-use-imagesgraphsdata-usgs-publications).

## Observaciones y canales

El archivo contiene 622.185 registros: 23 líneas de recorrido A-W y seis conectores AA, DD, FF, GG, OO y RR. Publica coordenadas NAD27 / UTM zona 11N en metros, distintas elevaciones en pies de agrimensura estadounidenses, altura del magnetómetro sobre el terreno en metros, fecha y hora, campo total `Mag_nT`, campo de estación base `BaseMag_nT` y `Diurnal_nT`. El Apéndice A define `Diurnal_nT` como observado menos base. El Apéndice B informa un campo local de 49.638 nT, declinación 12,7 grados este e inclinación 61,9 grados abajo.

El importador conserva todas las filas, canales, números de línea del archivo, identidad de línea, sección de fecha y fecha de cada fila. `*` se mantiene como dato faltante. Los dos valores cero de `Mag_nT` se conservan y marcan como centinelas; no se usan como rango físico. En 177.420 de las 622.185 filas, la fecha de fila difiere de la sección de fecha envolvente. Se conservan ambas representaciones porque la fuente no indica cuál debe reemplazar a la otra.

El paquete de perfiles del navegador ocupa 22.552.956 bytes comprimidos en 29 CSV completos. `overview.json` contiene 6.340 coordenadas en orden fuente para dibujar el mapa; es una reducción exclusivamente visual. Al seleccionar una línea, el navegador descarga su CSV y acepta la representación comprimida exacta o la representación CSV decodificada exacta. Esto contempla servidores estáticos que aplican `Content-Encoding: gzip`; en ambos casos verifica cantidad de bytes y SHA-256 fijados antes de analizar el contenido. Después verifica cantidad de filas y orden creciente de las líneas fuente. Un límite de 15 MB sin comprimir por perfil acota la respuesta y las asignaciones del análisis. El archivo original de 161 MB y la tabla normalizada completa de 118 MB quedan fuera del repositorio, en la raíz local de datos configurada.

## Prueba de cierre de canales

Para cada fila con valores numéricos y campo total no nulo, se calcula sin modificar la fuente:

\[
  r_i=M_i-B_i-D_i,
\]

donde \(M_i\) es `Mag_nT`, \(B_i\) es `BaseMag_nT` y \(D_i\) es `Diurnal_nT`. Se usan las 622.161 filas elegibles de los 29 perfiles, sin ajuste, filtrado ni selección basada en el residual. El resultado fijado es residual medio con signo \(3,9700\times10^{-5}\) nT, error absoluto medio 0,00227153 nT, máximo absoluto 0,01000000001 nT y 555.886/622.161 (89,35 %) dentro de 0,01 nT.

El umbral de 0,01 nT refleja la resolución decimal de serialización usada en este diagnóstico. No es incertidumbre provista por USGS, precisión instrumental, estimación de exactitud del levantamiento ni criterio de aceptación de una interpretación geológica. El residual muestra que los canales son ampliamente coherentes a la precisión impresa, con una cola medible en el último decimal; la aplicación conserva esa cola.

## Distancia y derivada a lo largo del perfil

La coordenada mostrada es la distancia acumulada entre coordenadas proyectadas consecutivas, según el orden original:

\[
  s_0=0,\qquad s_i=s_{i-1}+\sqrt{(E_i-E_{i-1})^2+(N_i-N_{i-1})^2}.
\]

Así se conserva una trayectoria medida, sin sustituirla por un perfil recto. Para distancias no uniformes, la derivada interior de Lagrange de tres puntos es

\[
 f'(s_i)=-\frac{h_+}{h_-(h_-+h_+)}f_{i-1}
 +\frac{h_+-h_-}{h_-h_+}f_i
 +\frac{h_-}{h_+(h_-+h_+)}f_{i+1},
\]

con \(h_-=s_i-s_{i-1}>0\) y \(h_+=s_{i+1}-s_i>0\). Los extremos usan la fórmula unilateral correspondiente. Si la ventana contiene un canal faltante o una posición repetida, el resultado no tiene soporte y no se interpola. La unidad es nT/m. Es una derivada direccional del perfil; no es el método Horizontal Gradient bidimensional ni calcula derivada vertical o profundidad.

## Métodos publicados y límites de implementación

USGS informa que continuó los perfiles 200 ft hacia arriba mediante filtrado de Fourier debido a los niveles altos de ruido. El informe usa Horizontal Gradient con ventanas de 31 puntos para picos y curvatura; Multiple-Source Werner con ventanas móviles de 175 puntos, tres soluciones de lámina por ventana, radio de agrupación de 15 % de la profundidad y grupos de al menos cinco soluciones; y Analytic Signal con ventanas de 31 puntos. El Horizontal Gradient supone contactos verticales y puede ubicarlos buzamiento abajo. El informe advierte sobre muchas soluciones someras ambiguas y que perfiles irregulares y dispersos no establecen rumbo ni continuidad de fallas.

El espacio de trabajo implementa un diagnóstico 1D de señal analítica de Fourier local al navegador y un barrido MSW de raíces polinomiales de Hansen–Simmonds, ambos ligados a la fuente. En MSW se pueden seleccionar 22 o las 175 observaciones por ventana del informe, entre 1 y 3 fuentes, y el mismo salto explícito para observaciones y avance de ventana. Un control previo limita el barrido a 10.000 ventanas. Cada ventana admitida conserva evidencia de residual y condicionamiento; se cuentan las rechazadas. Las raíces repetidas también se resumen mediante una regla explícita de componentes conexos: dos raíces se enlazan si su distancia euclidiana en (distancia del perfil, profundidad positiva hacia abajo) no supera el 15 % de la menor profundidad del par. Se exportan centroides aritméticos, extensiones de coordenadas, población y la marca de soporte mínimo de cinco raíces del informe. Se conservan todos los grupos bajo el umbral y todas las raíces originales.

Esta convención de agrupamiento es una reconstrucción transparente porque el informe USGS especifica radio y población mínima, pero no el algoritmo de agrupamiento de PDEPTH. El barrido no es una réplica de PDEPTH, no produce el buzamiento de lámina del informe y no calcula HG de reducción al polo o seudogravedad. Tampoco crea una sección geológica digitalizada ni recupera una fuente geológica. El informe advierte sobre ruido alto, gradientes abruptos, interpretaciones someras ambiguas, rumbo oblicuo o finito y errores de profundidad; sus resultados publicados son comparadores, no verdad de terreno implícita.

## Reproducción y referencias

Configure `GEOPHYSICS_LOCAL_DATA_ROOT` con una ruta absoluta fuera del repositorio o use `--data-root`. Adquiera primero el original fijado en el registro de fuentes y ejecute:

```powershell
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_flat.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_profiles.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
```

El segundo comando verifica el hash y tamaño de la tabla normalizada y las cantidades de filas antes de crear el paquete; rehúsa sobrescribir el destino. La compilación valida el manifiesto, el mapa, los 29 perfiles, los hashes y el límite total de datos. Las pruebas incluyen retención de filas, identidad, marcadores faltantes, distancia, derivada cuadrática no uniforme, posiciones repetidas y rechazo de ventanas sin soporte.

1. Phillips, J. D., Burton, B. L., Curry-Elrod, E., y Drellack, S. (2014). *A ground-based magnetic survey of Frenchman Flat, Nevada National Security Site and Nevada Test and Training Range, Nevada: Data release and preliminary interpretation*. USGS Open-File Report 2014-1187. [DOI](https://doi.org/10.3133/ofr20141187).
2. Nabighian, M. N. (1972). The analytic signal of two-dimensional magnetic bodies with polygonal cross-section: its properties and use for automated anomaly interpretation. *Geophysics*, 37(3), 507-517. [DOI](https://doi.org/10.1190/1.1440276).
3. Hansen, R. O., y Simmonds, M. (1993). Multiple-source Werner deconvolution. *Geophysics*, 58(12), 1792-1800. [DOI](https://doi.org/10.1190/1.1443397).
