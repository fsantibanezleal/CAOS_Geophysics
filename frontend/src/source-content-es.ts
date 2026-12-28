/** Spanish catalogue descriptions. Citations and identifiers retain their source spelling. */
export const sourceContentEs: Record<string, { name: string; use: string }> = {
  "usgs-truxton-gravity": { name: "Estaciones de gravedad ajustada de Truxton, USGS", use: "149 estaciones para controlar coordenadas, cierre de correcciones e incertidumbre. No se infiere una densidad verdadera ni elegibilidad para inversión." },
  "usgs-truxton-gravity-metadata": { name: "Metadatos gravimétricos de Truxton, USGS", use: "Metadatos del CSV de gravedad ajustada de Truxton." },
  "simpeg-gravity": { name: "Archivo del tutorial gravimétrico de SimPEG", use: "Observaciones sintéticas para comparar lectores locales. No son datos de campo." },
  "simpeg-magnetics": { name: "Archivo del tutorial magnético de SimPEG", use: "Observaciones magnéticas sintéticas para comparar lectores locales. No son datos de campo." },
  "original-synthetic": { name: "Casos sintéticos originales de Inverse Earth Studio", use: "Controles con verdad sintética conocida. No constituyen validación de campo." },
  "clear-lake-cl061": { name: "Estación EDI cl061 de Clear Lake, USGS", use: "Control del tensor medido a 42 frecuencias. El criterio isotrópico 1D rechaza la inversión estratificada." },
  "auslamp-nsw-c15": { name: "EDI medido C15 de AusLAMP, Nueva Gales del Sur", use: "Tensor medido a 35 frecuencias para evaluar elegibilidad M06. El control independiente del tensor complejo completo falló. No se realizó inversión estratificada." },
  "pygimli-slagdump": { name: "Perfil ERT 11 de Slagdump, pyGIMLi", use: "Posiciones de electrodos y resistencias de campo para lectura local." },
  "pygimli-koenigsee": { name: "Primeras llegadas de refracción de Koenigsee, pyGIMLi", use: "Tiempos de viaje entre fuentes y receptores. El archivo no contiene formas de onda para FWI." },
  "stead-metadata": { name: "Índice STEAD de formas de onda de sismos y ruido", use: "Índice verificado de 1.265.657 filas para el flujo M08/M13. Verificar metadatos no demuestra calidad de formas de onda ni generalización." },
  "bartlett-fgdc": { name: "Metadatos FGDC originales de Bartlett Springs, USGS", use: "Inspeccione magnitudes, correcciones de marea, deriva, Bouguer, terreno e isostasia y limitaciones del datum. No contiene mediciones ni habilita inversión." },
  "clear-lake-author-potentials-v2": { name: "Archivo de campos potenciales de Clear Lake, versión 2", use: "Inspección local de datos principales y grillas. Datum vertical, incertidumbre y altura de adquisición requieren verificación antes de modelar. No demuestra presencia de hidrógeno." },
  "sparc-northern-palmer-magnetic": { name: "Magnetometría aérea SPARC de Northern Palmer Land", use: "Canales procesados para evaluar geometría, altura, cruces e interpolación con líneas excluidas en M03. No son muestras instrumentales crudas ni una inversión de susceptibilidad aceptada." },
  "usgs-amargosa-aeromagnetic": { name: "Magnetometría aérea de Amargosa, USGS", use: "Geometría y anomalía nivelada por el proveedor para control M03 e interpolación enmascarada. No reproduce la grilla del proveedor ni valida una inversión." },
  "usgs-amargosa-full-1999-local": { name: "Archivo completo de Amargosa–Death Valley de 1999", use: "Adquisición local, procedencia de canales y control geométrico. La trayectoria del sensor requiere evidencia antes de invertir susceptibilidad M04." },
  "usgs-taos-airborne-lines": { name: "Líneas magnéticas de helicóptero de Taos, USGS", use: "Inventario de campo total y residuos corregidos, geometría de líneas y cruces. La altura de radar no es la trayectoria del sensor. No se realiza inversión." },
  "usgs-frenchman-flat-ground-magnetic": { name: "Perfiles magnéticos terrestres de Frenchman Flat, USGS", use: "Control de perfiles medidos y estudio de localización de fuentes. El informe describe ruido y soluciones ambiguas. Falta incertidumbre por lectura para validar un modelo inducido M04." },
  "scedc-fdsn-waveforms": { name: "Servicios FDSN de formas de onda de SCEDC", use: "Consulta de formas de onda, metadatos y catálogos. No es un conjunto fijo ni una descarga autorizada del servidor." },
  "openfwi-benchmark-suite": { name: "Conjunto sintético de referencia OpenFWI", use: "Investigación de FWI y evaluación de inversión aprendida. Considere escala, procedencia de la simulación y licencia antes de seleccionar o publicar un subconjunto." },
};

export const sourceQuantityEs: Record<string, string> = {
  "Complete Bouguer anomaly": "Anomalía Bouguer completa",
  "Gravity station metadata": "Metadatos de estaciones gravimétricas",
  "gravity gz": "Gravedad (archivo gzip)",
  "magnetic TMI": "Intensidad magnética total",
  "Ground-based total magnetic field, base-station field, and provider tabulated observed-minus-base profile anomaly": "Campo magnético terrestre total, campo de base y anomalía observada menos base del proveedor",
  "Helicopter survey flight-line channels: raw total field, IGRF-removed residual and final residual after provider corrections": "Líneas de helicóptero: campo total, residual sin IGRF y residual corregido",
  "provider-processed magnetic channels from raw total field through statistically levelled and microlevelled data": "Canales magnéticos procesados, desde campo total hasta nivelación y micronivelación",
  "uncorrected magnetic field, total-field anomaly and levelled total-field anomaly": "Campo sin corregir, anomalía de campo total y anomalía nivelada",
  "uncorrected TMI, diurnally corrected TMI, IGRF-removed TMI and final levelled TMI; also ground and remote magnetic channels": "Intensidad total cruda, corregida por variación diurna, sin IGRF y nivelada, con canales terrestres y remotos",
};

export const acquisitionEs: Record<string, string> = {
  fetch: "Descarga verificada", generated: "Generación local", manual: "Importación manual", "provider-link": "Enlace al proveedor",
};
