export type CourseText = readonly [string, string];

export interface ErtLesson {
  id: string;
  title: CourseText;
  explanation: CourseText[];
  equation: string;
  caption: CourseText;
  question: CourseText;
  answer: CourseText;
  command: string;
  limit: CourseText;
}

export const ertLessons: ErtLesson[] = [
  {
    id: "measurement",
    title: ["Read a four-electrode measurement", "Leer una medición de cuatro electrodos"],
    explanation: [
      ["A and B inject and return current. M and N measure the signed potential difference. Resistance R is the voltage divided by current, in ohms. Electrode order and polarity determine its sign.",
       "A y B inyectan y retornan corriente. M y N miden la diferencia de potencial con signo. La resistencia R es el voltaje dividido por la corriente, en ohmios. El orden y la polaridad determinan su signo."],
      ["The recorded synthetic control contains 28 electrodes and 82 quadrupoles. A quadrupole identifies four electrode indices, not a subsurface cell. Several readings can share electrodes and therefore share spatial information.",
       "El control sintético registrado contiene 28 electrodos y 82 cuadripolos. Un cuadripolo identifica cuatro índices de electrodos, no una celda del subsuelo. Varias lecturas pueden compartir electrodos y, por tanto, información espacial."],
    ],
    equation: "R = \\frac{V_M - V_N}{I_{AB}}",
    caption: ["R in Ω, voltage in V and current in A.", "R en Ω, voltaje en V y corriente en A."],
    question: ["What happens to R if M and N are exchanged while current polarity stays fixed?", "¿Qué ocurre con R si se intercambian M y N y se mantiene la polaridad de la corriente?"],
    answer: ["The voltage difference and R change sign. Replacing R with its absolute value would conceal a polarity error.", "La diferencia de potencial y R cambian de signo. Usar el valor absoluto de R ocultaría un error de polaridad."],
    command: "python data-pipeline/ert.py --qc-only --data-root DATA_ROOT",
    limit: ["The provider field file has separate rights restrictions. The course uses only the committed synthetic control.", "El archivo de campo del proveedor tiene restricciones de derechos independientes. El curso usa solo el control sintético versionado."],
  },
  {
    id: "geometry",
    title: ["Convert resistance to apparent resistivity", "Convertir resistencia en resistividad aparente"],
    explanation: [
      ["For a flat homogeneous half-space, the potential from a point source decays with inverse distance. Superposing the source and sink potentials yields the signed geometric factor below. Apparent resistivity multiplies measured resistance by this factor.",
       "En un semiespacio plano y homogéneo, el potencial de una fuente puntual decae con la distancia inversa. La superposición de los potenciales de fuente y sumidero produce el factor geométrico con signo. La resistividad aparente multiplica la resistencia medida por ese factor."],
      ["For equally spaced A, M, N, B on a flat line, the factor reduces to 2πa. Change the spacing in the exercise to see how geometry changes apparent resistivity at fixed resistance. The actual topographic workflow computes numerical factors using the surface geometry.",
       "Para A, M, N y B equiespaciados en una línea plana, el factor se reduce a 2πa. Cambie la separación para ver cómo la geometría cambia la resistividad aparente a resistencia fija. El flujo topográfico calcula factores numéricos con la geometría de la superficie."],
    ],
    equation: "k = \\frac{2\\pi}{1/r_{AM}-1/r_{AN}-1/r_{BM}+1/r_{BN}},\\quad \\rho_a=kR",
    caption: ["Distances r in m, k in m and apparent resistivity in Ω m.", "Distancias r en m, k en m y resistividad aparente en Ω m."],
    question: ["Does a doubled Wenner spacing at fixed R double the apparent resistivity?", "¿Duplicar la separación Wenner a R fija duplica la resistividad aparente?"],
    answer: ["Yes for this flat analytical example, since k = 2πa. In a real survey R also changes with spacing, and topography can change k.", "Sí en este ejemplo analítico plano, porque k = 2πa. En un levantamiento real R también cambia con la separación y la topografía puede cambiar k."],
    command: "python data-pipeline/ert_synthetic_experiment.py --output E:/_Temp/ert-course-control.json",
    limit: ["Apparent resistivity is a geometry-dependent response. It is not the resistivity at a unique depth.", "La resistividad aparente es una respuesta dependiente de la geometría. No es la resistividad a una profundidad única."],
  },
  {
    id: "validation",
    title: ["Test prediction on withheld readings", "Evaluar la predicción con lecturas reservadas"],
    explanation: [
      ["The inversion fits a regularized resistivity model using training readings. A homogeneous baseline is estimated from training data only. Both models predict the withheld readings, and their log-resistance errors are compared.",
       "La inversión ajusta un modelo de resistividad regularizado con lecturas de entrenamiento. La referencia homogénea se estima solo con esos datos. Ambos modelos predicen las lecturas reservadas y se comparan sus errores de log-resistencia."],
      ["The spacing-stratified split withholds approximately every fifth reading within each spacing group. A separate fit withholds the central 40–60% of survey midpoints. Shared electrodes make the first split a weaker spatial challenge. Each split has its own training-only baseline.",
       "La partición estratificada por separación reserva aproximadamente una de cada cinco lecturas por grupo. Otro ajuste reserva el 40–60% central de los puntos medios. Los electrodos compartidos hacen que la primera prueba espacial sea menos exigente. Cada partición tiene su propia referencia de entrenamiento."],
    ],
    equation: "\\mathrm{RMSE}_{\\ln R}=\\sqrt{\\frac{1}{n}\\sum_{j=1}^{n}(\\ln R_j-\\ln \\widehat R_j)^2},\\quad \\Delta=1-\\frac{\\mathrm{RMSE}_{model}}{\\mathrm{RMSE}_{base}}",
    caption: ["Improvement Δ is relative to the matching baseline. The declared gate is at least 10% on both splits with normal stops.", "La mejora Δ es relativa a la referencia correspondiente. El criterio declarado exige al menos 10% en ambas particiones con paradas normales."],
    question: ["Would a low training error alone establish predictive performance?", "¿Un error bajo de entrenamiento basta para establecer capacidad predictiva?"],
    answer: ["No. A flexible model can fit training readings while failing on withheld data. The blocked test can refute the claim even when the stratified split passes.", "No. Un modelo flexible puede ajustar el entrenamiento y fallar en datos reservados. La prueba por bloque puede refutar la afirmación aunque pase la partición estratificada."],
    command: "python -m pytest tests/numerics/test_ert.py -k field_holdout_and_inverse_gate",
    limit: ["These two tests use one synthetic line. They do not establish transfer to another site or a calibrated uncertainty interval.", "Estas dos pruebas usan una línea sintética. No establecen transferencia a otro sitio ni un intervalo de incertidumbre calibrado."],
  },
  {
    id: "interpretation",
    title: ["Inspect the model and its sensitivity", "Inspeccionar el modelo y su sensibilidad"],
    explanation: [
      ["The parameter mesh stores one recovered resistivity per cell. The sensitivity summary describes how strongly the data respond to changes in each parameter. Low sensitivity warns that the regularizer can dominate the displayed model.",
       "La malla de parámetros almacena una resistividad recuperada por celda. El resumen de sensibilidad describe cuánto responden los datos a cambios en cada parámetro. Una sensibilidad baja advierte que la regularización puede dominar el modelo mostrado."],
      ["The synthetic control has a known conductive body, allowing a comparison at cell centers. Select a cell and switch between recovered resistivity, sensitivity and the known synthetic truth. Compare the values before interpreting a boundary. A field survey has no such truth array.",
       "El control sintético tiene un cuerpo conductor conocido y permite comparar centros de celdas. Seleccione una celda y cambie entre resistividad recuperada, sensibilidad y verdad sintética. Compare los valores antes de interpretar un límite. Un levantamiento de campo no tiene esa verdad."],
    ],
    equation: "\\delta\\mathbf{d}\\simeq\\mathbf{J}\\,\\delta\\mathbf{m},\\quad J_{ij}=\\frac{\\partial d_i}{\\partial m_j}",
    caption: ["The Jacobian relates small parameter changes to data changes near the current model.", "El jacobiano relaciona pequeños cambios de parámetros con cambios en los datos cerca del modelo actual."],
    question: ["Does a high sensitivity value prove the recovered cell is unique?", "¿Una sensibilidad alta demuestra que la celda recuperada es única?"],
    answer: ["No. Sensitivity measures local response. Correlated Jacobian columns and regularization can still permit multiple models consistent with the readings.", "No. La sensibilidad mide la respuesta local. Las columnas correlacionadas del jacobiano y la regularización aún permiten múltiples modelos compatibles con las lecturas."],
    command: "python data-pipeline/ert_synthetic_experiment.py --output E:/_Temp/ert-course-control.json",
    limit: ["Coverage is a sensitivity summary, not a posterior probability. Synthetic truth error cannot be interpreted as field accuracy.", "La cobertura es un resumen de sensibilidad, no una probabilidad posterior. El error respecto de la verdad sintética no representa precisión de campo."],
  },
];

export function flatWenner(spacing: number, resistance: number) {
  if (!Number.isFinite(spacing) || spacing <= 0 || !Number.isFinite(resistance)) {
    throw new RangeError("Finite resistance and positive finite spacing required");
  }
  const factor = 2 * Math.PI * spacing;
  return { factor, apparentResistivity: factor * resistance };
}

export function lessonPosition(id: string | null) {
  const index = ertLessons.findIndex(lesson => lesson.id === id);
  return index < 0 ? 0 : index;
}

