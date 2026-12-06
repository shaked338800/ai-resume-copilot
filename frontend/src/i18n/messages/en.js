// English interface text: the source of truth for every translation key.
// Placeholders are written {name}; a value may also be an object of plural
// forms ({ one, other, ... }) chosen with Intl.PluralRules from {count}.
// `npm run i18n:check` verifies that every language has the same keys and
// the same placeholders as this file.
//
// Only interface text lives here. Resume quotes, job-description text and
// AI-written analysis content are shown as they arrive, never translated.

const en = {
  meta: {
    title: "AI Resume Copilot",
    description:
      "Check how well your resume matches a job description, see the evidence behind the score, and prepare for the interview.",
  },

  nav: {
    home: "AI Resume Copilot, back to top",
    label: "Main",
    howItWorks: "How it works",
    github: "GitHub",
  },

  language: {
    button: "Language: {language}. Change language",
    menu: "Choose a language",
  },

  hero: {
    eyebrow: "Resume vs. job description",
    title: "See how your resume <accent>measures up</accent> to the job.",
    lede:
      "Upload your resume and paste a job description. You get a match score built from evidence in your resume, the gaps to close, and the questions to prepare for.",
    cta: "Start an analysis",
  },

  benefits: {
    label: "How it works",
    score: {
      title: "Evidence-based score",
      text: "Each requirement is checked against your resume. The score is calculated from that evidence, not guessed by the AI.",
    },
    rewrites: {
      title: "Grounded rewrites",
      text: "Bullets are reworded from lines already in your resume. Claims that can't be verified are removed.",
    },
    interview: {
      title: "Interview prep for the role",
      text: "Questions matched to the role, its seniority and your gaps, partly from a curated question bank.",
    },
  },

  example: {
    label: "Example analysis with sample data, not your results",
    badge: "Example",
    role: "Backend Engineer · sample resume",
    scoreLabel: "Example score {score} out of 100",
    meta: "Required: {met} met · {partial} partly met · {missing} missing",
    caption: "Sample data for illustration. Your analysis appears below the form.",
  },

  form: {
    sectionLabel: "Analyze your resume",
    resumeLabel: "Your resume",
    dropTitle: "Drop your PDF here",
    or: "or",
    chooseFile: "Choose a file",
    dropHint: "PDF with selectable text, up to 5 MB",
    fileMeta: "PDF, {size}",
    sizeKb: "{size} KB",
    sizeMb: "{size} MB",
    removeFile: "Remove {name}",
    jobLabel: "Job description",
    jobPlaceholder: "Paste the full job description, including requirements and nice-to-haves.",
    charCount: "{count} / {max} characters",
    privacyNote: "Your resume text is sent to AI providers for this analysis. This app doesn't save it.",
    languageNote: "Analysis currently works best with resumes and job descriptions written in English.",
    submit: "Analyze match",
    submitting: "Analyzing...",
    errors: {
      notPdf: "Choose a PDF file. Other formats aren't supported yet.",
      tooLarge: "This PDF is larger than 5 MB. Upload a smaller file.",
      missingFile: "Add your resume as a PDF to continue.",
      missingJob: "Paste the job description to continue.",
    },
  },

  status: {
    loadingTitle: "Analyzing your resume",
    loadingText:
      "Checking each job requirement against your resume. This can take a little while, so keep this page open.",
    errorTitle: "The analysis didn't finish",
    serverDetail: "Message from the server:",
  },

  // Shown in place of the server's message when the interface isn't in
  // English. Chosen from the HTTP status and the structured `reason` field,
  // never by reading the message text.
  apiErrors: {
    network: "Could not reach the API at {url}. Is the backend running?",
    generic: "Something went wrong while analyzing the resume.",
    tooLarge: "The uploaded PDF is too large (max 5 MB).",
    invalidInput: "The resume or job description couldn't be used.",
    rateLimit: "Too many requests. Please wait a minute and try again.",
    rateLimitPerMinute: "The free AI provider's per-minute usage limit was reached. Please wait a moment and try again.",
    rateLimitDaily: "The free AI provider's daily usage limit has been reached. Please try again later.",
    rateLimitTooLarge:
      "This resume and job description are too long for the AI provider's current limits. Try shortening the job description and analyzing again.",
    unavailable: "The AI service is temporarily unavailable. Please try again later.",
    badResponse: "The AI service didn't return a usable analysis. Please try again.",
    server: "An unexpected error occurred while analyzing the resume. Please try again.",
  },

  score: {
    ringLabel: "Match score {score} out of 100, {band}",
    bands: {
      weak: "Weak match",
      partial: "Partial match",
      good: "Good match",
      strong: "Strong match",
    },
  },

  states: {
    met: "Met",
    partial: "Partly met",
    missing: "Missing",
  },

  coverage: {
    required: "Required",
    optional: "Nice to have",
    met: "{count} of {total} met",
    partial: "{count} partly met",
    missing: "{count} missing",
    separator: ", ",
    barLabel: "{group}: {sentence}",
    segmentTitle: "{state}: {requirement}",
    evidenceToggle: "See the evidence for each requirement",
    niceToHaveMarker: "(nice to have)",
  },

  // Gaps and requirement notes, built from the API's structured gap data.
  // In English these reproduce the API's own sentences word for word.
  gaps: {
    optionalLabel: "Nice to have:",
    negated: "the resume states no experience with it",
    transferable: "transferable: {skills}",
    yearsShort: "about {found} years found for {required}+ required",
    listed: "listed, but not shown in work or project experience",
    shown: "shown: {items}",
    partlyShown: "partly shown: {items}",
    missing: "missing: {items}",
    partSeparator: "; ",
    related: "not shown; related experience: {skills}",
    partly: "only partly shown",
    notAssessed: "not assessed",
    notShown: "not shown in the resume",
    unverified: "(no verifiable resume quote)",
    noteEnd: ".",
    injection: {
      resume: "Red flag: instruction-like text aimed at AI screening was removed from the resume",
      jobDescription: "Red flag: instruction-like text aimed at AI screening was removed from the job description",
      both: "Red flag: instruction-like text aimed at AI screening was removed from the resume and job description",
    },
  },

  results: {
    // Shown when the analysis was written in another language than the one
    // now selected. Keyed by the analysis's language.
    contentNote: {
      en: "This analysis was written in English. To get it in another language, select that language and analyze again. Quotes from your resume and the job description are shown exactly as written.",
      he: "This analysis was written in Hebrew. To get it in English, analyze again with English selected. Quotes from your resume and the job description are shown exactly as written.",
      es: "This analysis was written in Spanish. To get it in English, analyze again with English selected. Quotes from your resume and the job description are shown exactly as written.",
    },
    injectionNotice:
      "Some text looked like instructions aimed at an AI reviewer, so it was left out of the analysis. If it was ordinary resume content, the score may not reflect it.",
    tabsLabel: "Analysis details",
    tabs: {
      fit: "Strengths and gaps",
      edits: "Resume edits",
      interview: "Interview prep",
    },
    strengths: "Strengths",
    gaps: "Gaps to close",
    noStrengths: "No strengths could be confirmed from your resume for this role.",
    noGaps: "Your resume covers every requirement we found.",
    bulletsTitle: "Rewritten resume bullets",
    bulletsLede: "Each one restates something already in your resume, worded for this job.",
    noBullets: "No bullets could be rewritten using only facts from your resume.",
    basedOn: "Based on:",
    suggestions: "Suggestions",
    keywordsTitle: "Keywords from the job description",
    keywordsLede: "Add these only where they truthfully describe your experience.",
    questionsTitle: "Questions to prepare for",
    questionsLede: "Based on the job's requirements and the gaps in your resume.",
    noQuestions: "No interview questions were generated for this analysis.",
    sourceRetrieved: "From our question bank",
    sourceGenerated: "Written for this role",
  },

  actions: {
    copy: "Copy",
    copied: "Copied",
    copyFailed: "Copy failed",
    copyBullet: "Copy bullet: {text}",
    copyAll: "Copy all",
    copiedAll: { one: "Copied {count} bullet", other: "Copied {count} bullets" },
    copyAllLabel: { one: "Copy {count} rewritten bullet", other: "Copy all {count} rewritten bullets" },
    download: "Download report",
    downloading: "Preparing PDF…",
    downloaded: "Report downloaded",
    downloadFailed: "Couldn't create the PDF",
  },

  disclaimer: "Scores reflect what your resume shows, not your real-world ability. Review every suggestion before using it.",

  report: {
    brand: "AI RESUME COPILOT",
    title: "Resume match report",
    subject: "Resume analysis from AI Resume Copilot",
    generated: "Generated {date}",
    matchScore: "MATCH SCORE",
    breakdownTitle: "Requirement breakdown",
    breakdownLede: "How each requirement in the job description is supported by your resume.",
    improvementTitle: "Resume improvement suggestions",
    interviewTitle: "Interview preparation",
    interviewLede: "Questions to prepare for, based on the job's requirements and the gaps in your resume.",
    aboutTitle: "About this report",
    footer: "AI Resume Copilot · Resume match report",
    page: "Page {page} of {pages}",
    contentNote: {
      en: "The analysis text in this report is in English; quotes are shown exactly as written.",
      he: "The analysis text in this report is in Hebrew; quotes are shown exactly as written.",
      es: "The analysis text in this report is in Spanish; quotes are shown exactly as written.",
    },
  },
};

export default en;
