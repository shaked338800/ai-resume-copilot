// Spanish interface text. Same keys and placeholders as en.js.
// Style: neutral Spanish addressed with "tú", as is usual for consumer
// software. "IA" is the standard Spanish abbreviation for AI; technology
// names, the product name and file formats stay in English.

const es = {
  meta: {
    title: "AI Resume Copilot",
    description:
      "Comprueba cuánto encaja tu currículum con la descripción de un puesto, consulta las evidencias detrás de la puntuación y prepárate para la entrevista.",
  },

  nav: {
    home: "AI Resume Copilot, volver al inicio",
    label: "Principal",
    howItWorks: "Cómo funciona",
    github: "GitHub",
  },

  language: {
    button: "Idioma: {language}. Cambiar idioma",
    menu: "Elige un idioma",
  },

  hero: {
    eyebrow: "Currículum vs. descripción del puesto",
    title: "Descubre cómo <accent>encaja</accent> tu currículum con el puesto.",
    lede:
      "Sube tu currículum y pega la descripción del puesto. Obtendrás una puntuación de compatibilidad basada en evidencias de tu currículum, las carencias que conviene cubrir y las preguntas que debes preparar.",
    cta: "Empezar un análisis",
  },

  benefits: {
    label: "Cómo funciona",
    score: {
      title: "Puntuación basada en evidencias",
      text: "Cada requisito se contrasta con tu currículum. La puntuación se calcula a partir de esas evidencias; la IA no la adivina.",
    },
    rewrites: {
      title: "Reformulaciones fundamentadas",
      text: "Las viñetas se reformulan a partir de líneas que ya están en tu currículum. Se eliminan las afirmaciones que no se pueden verificar.",
    },
    interview: {
      title: "Preparación de la entrevista",
      text: "Preguntas adaptadas al puesto, a su nivel de experiencia y a tus carencias, en parte de un banco de preguntas seleccionadas.",
    },
  },

  example: {
    label: "Análisis de ejemplo con datos de muestra, no son tus resultados",
    badge: "Ejemplo",
    role: "Backend Engineer · currículum de ejemplo",
    scoreLabel: "Puntuación de ejemplo: {score} de 100",
    meta: "Obligatorios: {met} cumplidos · {partial} en parte · {missing} sin cumplir",
    caption: "Datos de muestra a modo de ilustración. Tu análisis aparecerá debajo del formulario.",
  },

  form: {
    sectionLabel: "Analiza tu currículum",
    resumeLabel: "Tu currículum",
    dropTitle: "Suelta aquí tu PDF",
    or: "o",
    chooseFile: "Elegir un archivo",
    dropHint: "PDF con texto seleccionable, hasta 5 MB",
    fileMeta: "PDF, {size}",
    sizeKb: "{size} KB",
    sizeMb: "{size} MB",
    removeFile: "Quitar {name}",
    jobLabel: "Descripción del puesto",
    jobPlaceholder: "Pega la descripción completa del puesto, incluidos los requisitos obligatorios y los deseables.",
    charCount: "{count} / {max} caracteres",
    privacyNote:
      "El texto de tu currículum se envía a proveedores de IA para este análisis. Esta aplicación no lo guarda.",
    languageNote:
      "El análisis se redactará en español. Por ahora, la puntuación es más precisa con currículums y descripciones de puestos redactados en inglés.",
    submit: "Analizar compatibilidad",
    submitting: "Analizando...",
    errors: {
      notPdf: "Elige un archivo PDF. Todavía no se admiten otros formatos.",
      tooLarge: "Este PDF supera los 5 MB. Sube un archivo más pequeño.",
      missingFile: "Añade tu currículum en PDF para continuar.",
      missingJob: "Pega la descripción del puesto para continuar.",
    },
  },

  status: {
    loadingTitle: "Analizando tu currículum",
    loadingText:
      "Estamos contrastando cada requisito del puesto con tu currículum. Puede tardar un poco, así que mantén esta página abierta.",
    errorTitle: "El análisis no se completó",
    serverDetail: "Mensaje del servidor:",
  },

  apiErrors: {
    network: "No se pudo conectar con la API en {url}. ¿Está en marcha el backend?",
    generic: "Algo salió mal al analizar el currículum.",
    tooLarge: "El PDF subido es demasiado grande (máx. 5 MB).",
    invalidInput: "No se pudo usar el currículum o la descripción del puesto.",
    rateLimit: "Demasiadas solicitudes. Espera un minuto y vuelve a intentarlo.",
    rateLimitPerMinute:
      "Se alcanzó el límite de uso por minuto del proveedor de IA gratuito. Espera un momento y vuelve a intentarlo.",
    rateLimitDaily: "Se alcanzó el límite de uso diario del proveedor de IA gratuito. Vuelve a intentarlo más tarde.",
    rateLimitTooLarge:
      "El currículum y la descripción del puesto son demasiado largos para los límites actuales del proveedor de IA. Prueba a acortar la descripción del puesto y vuelve a analizar.",
    unavailable: "El servicio de IA no está disponible temporalmente. Vuelve a intentarlo más tarde.",
    badResponse: "El servicio de IA no devolvió un análisis utilizable. Vuelve a intentarlo.",
    server: "Se produjo un error inesperado al analizar el currículum. Vuelve a intentarlo.",
  },

  score: {
    ringLabel: "Puntuación de compatibilidad: {score} de 100, {band}",
    bands: {
      weak: "Compatibilidad baja",
      partial: "Compatibilidad parcial",
      good: "Buena compatibilidad",
      strong: "Compatibilidad alta",
    },
  },

  states: {
    met: "Cumple",
    partial: "Cumple en parte",
    missing: "No cumple",
  },

  coverage: {
    required: "Obligatorios",
    optional: "Deseables",
    met: { one: "{count} de {total} cumplido", other: "{count} de {total} cumplidos" },
    partial: { one: "{count} cumplido en parte", other: "{count} cumplidos en parte" },
    missing: "{count} sin cumplir",
    separator: ", ",
    barLabel: "{group}: {sentence}",
    segmentTitle: "{state}: {requirement}",
    evidenceToggle: "Ver las evidencias de cada requisito",
    niceToHaveMarker: "(deseable)",
  },

  gaps: {
    optionalLabel: "Deseable:",
    negated: "el currículum indica que no hay experiencia en esto",
    transferable: "experiencia transferible: {skills}",
    yearsShort: "se encontraron unos {found} años de experiencia; se requieren al menos {required}",
    listed: "aparece en la lista de habilidades, pero no en la experiencia laboral ni en proyectos",
    shown: "demostrado: {items}",
    partlyShown: "demostrado en parte: {items}",
    missing: "falta: {items}",
    partSeparator: "; ",
    related: "no se demuestra; experiencia relacionada: {skills}",
    partly: "solo se demuestra en parte",
    notAssessed: "no evaluado",
    notShown: "no aparece en el currículum",
    unverified: "(sin una cita verificable del currículum)",
    noteEnd: ".",
    injection: {
      resume: "Alerta: se eliminó del currículum un texto que parecía contener instrucciones para un sistema de selección con IA",
      jobDescription: "Alerta: se eliminó de la descripción del puesto un texto que parecía contener instrucciones para un sistema de selección con IA",
      both: "Alerta: se eliminó del currículum y de la descripción del puesto un texto que parecía contener instrucciones para un sistema de selección con IA",
    },
  },

  results: {
    contentNote: {
      en: "Este análisis se redactó en inglés. Para obtenerlo en español, vuelve a analizar con el español seleccionado. Las citas de tu currículum y de la descripción del puesto se muestran tal como están escritas.",
      he: "Este análisis se redactó en hebreo. Para obtenerlo en español, vuelve a analizar con el español seleccionado. Las citas de tu currículum y de la descripción del puesto se muestran tal como están escritas.",
      es: "Este análisis se redactó en español. Para obtenerlo en otro idioma, selecciónalo y vuelve a analizar. Las citas de tu currículum y de la descripción del puesto se muestran tal como están escritas.",
    },
    injectionNotice:
      "Parte del texto parecía contener instrucciones dirigidas a un revisor de IA, así que se excluyó del análisis. Si era contenido normal del currículum, es posible que la puntuación no lo refleje.",
    tabsLabel: "Detalles del análisis",
    tabs: {
      fit: "Fortalezas y carencias",
      edits: "Mejoras del currículum",
      interview: "Preparar la entrevista",
    },
    strengths: "Fortalezas",
    gaps: "Carencias por cubrir",
    noStrengths: "No se pudo confirmar ninguna fortaleza en tu currículum para este puesto.",
    noGaps: "Tu currículum cubre todos los requisitos que encontramos.",
    bulletsTitle: "Viñetas del currículum reformuladas",
    bulletsLede: "Cada una reformula algo que ya está en tu currículum, redactado para este puesto.",
    noBullets: "No se pudo reformular ninguna viñeta usando solo datos de tu currículum.",
    basedOn: "Basado en:",
    suggestions: "Sugerencias",
    keywordsTitle: "Palabras clave de la descripción del puesto",
    keywordsLede: "Añádelas solo donde describan fielmente tu experiencia.",
    questionsTitle: "Preguntas que conviene preparar",
    questionsLede: "Basadas en los requisitos del puesto y en las carencias de tu currículum.",
    noQuestions: "No se generaron preguntas de entrevista para este análisis.",
    sourceRetrieved: "De nuestro banco de preguntas",
    sourceGenerated: "Escrita para este puesto",
  },

  actions: {
    copy: "Copiar",
    copied: "Copiado",
    copyFailed: "No se pudo copiar",
    copyBullet: "Copiar viñeta: {text}",
    copyAll: "Copiar todo",
    copiedAll: { one: "{count} viñeta copiada", other: "{count} viñetas copiadas" },
    copyAllLabel: { one: "Copiar {count} viñeta reformulada", other: "Copiar las {count} viñetas reformuladas" },
    download: "Descargar informe",
    downloading: "Preparando el PDF…",
    downloaded: "Informe descargado",
    downloadFailed: "No se pudo crear el PDF",
  },

  disclaimer:
    "Las puntuaciones reflejan lo que muestra tu currículum, no tu capacidad real. Revisa cada sugerencia antes de usarla.",

  report: {
    brand: "AI RESUME COPILOT",
    title: "Informe de compatibilidad del currículum",
    subject: "Análisis de currículum de AI Resume Copilot",
    generated: "Generado el {date}",
    matchScore: "PUNTUACIÓN DE COMPATIBILIDAD",
    breakdownTitle: "Desglose de requisitos",
    breakdownLede: "Cómo respalda tu currículum cada requisito de la descripción del puesto.",
    improvementTitle: "Sugerencias para mejorar el currículum",
    interviewTitle: "Preparación de la entrevista",
    interviewLede:
      "Preguntas que conviene preparar, basadas en los requisitos del puesto y en las carencias de tu currículum.",
    aboutTitle: "Sobre este informe",
    footer: "AI Resume Copilot · Informe de compatibilidad del currículum",
    page: "Página {page} de {pages}",
    contentNote: {
      en: "El texto del análisis de este informe está en inglés; las citas se muestran tal como están escritas.",
      he: "El texto del análisis de este informe está en hebreo; las citas se muestran tal como están escritas.",
      es: "El texto del análisis de este informe está en español; las citas se muestran tal como están escritas.",
    },
  },
};

export default es;
