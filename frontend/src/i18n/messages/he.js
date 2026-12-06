// Hebrew interface text. Same keys and placeholders as en.js.
// Style: gender-neutral wherever natural - impersonal plural ("מעלים",
// "מדביקים"), infinitives and nouns for actions ("בחירת קובץ"), and "שלך",
// which is written the same for every reader. Technology names, the product
// name and file formats stay in English.

const he = {
  meta: {
    title: "AI Resume Copilot",
    description:
      "בדיקה עד כמה קורות החיים שלך מתאימים לתיאור משרה, עם הראיות שמאחורי הציון והכנה לראיון.",
  },

  nav: {
    home: "AI Resume Copilot, חזרה לראש הדף",
    label: "ראשי",
    howItWorks: "איך זה עובד",
    github: "GitHub",
  },

  language: {
    button: "שפה: {language}. החלפת שפה",
    menu: "בחירת שפה",
  },

  hero: {
    eyebrow: "קורות חיים מול תיאור משרה",
    title: "עד כמה קורות החיים שלך <accent>מתאימים</accent> למשרה?",
    lede:
      "מעלים קורות חיים, מדביקים תיאור משרה ומקבלים ציון התאמה שמבוסס על ראיות מתוך קורות החיים, את הפערים שכדאי לסגור ואת השאלות שכדאי להתכונן אליהן.",
    cta: "להתחלת ניתוח",
  },

  benefits: {
    label: "איך זה עובד",
    score: {
      title: "ציון שמבוסס על ראיות",
      text: "כל דרישה נבדקת מול קורות החיים שלך. הציון מחושב מתוך הראיות האלה, ולא מנוחש על ידי הבינה המלאכותית.",
    },
    rewrites: {
      title: "ניסוח מחדש על בסיס עובדות",
      text: "הסעיפים מנוסחים מחדש מתוך שורות שכבר מופיעות בקורות החיים שלך. טענות שאי אפשר לאמת מוסרות.",
    },
    interview: {
      title: "הכנה לראיון לתפקיד הזה",
      text: "שאלות שמותאמות לתפקיד, לרמת הבכירות ולפערים שלך, חלקן ממאגר שאלות שנבחרו בקפידה.",
    },
  },

  example: {
    label: "ניתוח לדוגמה על נתוני הדגמה, לא התוצאות שלך",
    badge: "דוגמה",
    role: "Backend Engineer · קורות חיים לדוגמה",
    scoreLabel: "ציון לדוגמה: {score} מתוך 100",
    meta: "חובה: {met} מתקיימות · {partial} מתקיימות חלקית · {missing} חסרה",
    caption: "נתונים לדוגמה להמחשה בלבד. הניתוח שלך יופיע מתחת לטופס.",
  },

  form: {
    sectionLabel: "ניתוח קורות החיים שלך",
    resumeLabel: "קורות החיים שלך",
    dropTitle: "אפשר לגרור לכאן קובץ PDF",
    or: "או",
    chooseFile: "בחירת קובץ",
    dropHint: "PDF עם טקסט שניתן לסמן, עד 5MB",
    fileMeta: "PDF, {size}",
    sizeKb: "{size} KB",
    sizeMb: "{size} MB",
    removeFile: "הסרת {name}",
    jobLabel: "תיאור המשרה",
    jobPlaceholder: "יש להדביק כאן את תיאור המשרה המלא, כולל דרישות החובה והדרישות שמהוות יתרון.",
    charCount: "{count} / {max} תווים",
    privacyNote: "הטקסט של קורות החיים נשלח לספקי בינה מלאכותית לצורך הניתוח הזה. האפליקציה לא שומרת אותו.",
    languageNote: "בשלב זה הניתוח עובד הכי טוב עם קורות חיים ותיאורי משרה באנגלית.",
    submit: "ניתוח התאמה",
    submitting: "מתבצע ניתוח...",
    errors: {
      notPdf: "יש לבחור קובץ PDF. פורמטים אחרים עדיין לא נתמכים.",
      tooLarge: "קובץ ה-PDF גדול מ-5MB. יש להעלות קובץ קטן יותר.",
      missingFile: "כדי להמשיך, יש להוסיף את קורות החיים כקובץ PDF.",
      missingJob: "כדי להמשיך, יש להדביק את תיאור המשרה.",
    },
  },

  status: {
    loadingTitle: "מנתחים את קורות החיים שלך",
    loadingText:
      "בודקים כל דרישה של המשרה מול קורות החיים שלך. זה יכול לקחת קצת זמן, לכן כדאי להשאיר את הדף פתוח.",
    errorTitle: "הניתוח לא הושלם",
    serverDetail: "ההודעה מהשרת:",
  },

  apiErrors: {
    network: "לא ניתן להתחבר ל-API בכתובת {url}. האם השרת פועל?",
    generic: "משהו השתבש במהלך ניתוח קורות החיים.",
    tooLarge: "קובץ ה-PDF שהועלה גדול מדי (עד 5MB).",
    invalidInput: "לא ניתן היה להשתמש בקורות החיים או בתיאור המשרה.",
    rateLimit: "נשלחו יותר מדי בקשות. כדאי לחכות דקה ולנסות שוב.",
    rateLimitPerMinute: "הגענו למגבלת השימוש לדקה של ספק הבינה המלאכותית החינמי. כדאי לחכות רגע ולנסות שוב.",
    rateLimitDaily: "הגענו למגבלת השימוש היומית של ספק הבינה המלאכותית החינמי. אפשר לנסות שוב מאוחר יותר.",
    rateLimitTooLarge:
      "קורות החיים ותיאור המשרה ארוכים מדי למגבלות הנוכחיות של ספק הבינה המלאכותית. כדאי לקצר את תיאור המשרה ולנסות שוב.",
    unavailable: "שירות הבינה המלאכותית אינו זמין כרגע. אפשר לנסות שוב מאוחר יותר.",
    badResponse: "שירות הבינה המלאכותית לא החזיר ניתוח שאפשר להשתמש בו. כדאי לנסות שוב.",
    server: "אירעה שגיאה לא צפויה במהלך ניתוח קורות החיים. כדאי לנסות שוב.",
  },

  score: {
    ringLabel: "ציון התאמה {score} מתוך 100, {band}",
    bands: {
      weak: "התאמה חלשה",
      partial: "התאמה חלקית",
      good: "התאמה טובה",
      strong: "התאמה חזקה",
    },
  },

  states: {
    met: "מתקיימת",
    partial: "מתקיימת חלקית",
    missing: "חסרה",
  },

  coverage: {
    required: "דרישות חובה",
    optional: "יתרונות",
    met: { one: "{count} מתוך {total} מתקיימת", other: "{count} מתוך {total} מתקיימות" },
    partial: { one: "{count} מתקיימת חלקית", other: "{count} מתקיימות חלקית" },
    missing: { one: "{count} חסרה", other: "{count} חסרות" },
    separator: ", ",
    barLabel: "{group}: {sentence}",
    segmentTitle: "{state}: {requirement}",
    evidenceToggle: "הצגת הראיות לכל דרישה",
    niceToHaveMarker: "(יתרון)",
  },

  gaps: {
    optionalLabel: "יתרון:",
    negated: "לפי קורות החיים, אין ניסיון בזה",
    transferable: "ניסיון קרוב: {skills}",
    yearsShort: "נמצאו כ-{found} שנות ניסיון, ונדרשות לפחות {required}",
    listed: "מופיע ברשימת הכישורים, אבל לא בניסיון התעסוקתי או בפרויקטים",
    shown: "מופיע: {items}",
    partlyShown: "מופיע חלקית: {items}",
    missing: "חסר: {items}",
    partSeparator: "; ",
    related: "לא מופיע; ניסיון קרוב: {skills}",
    partly: "מופיע רק באופן חלקי",
    notAssessed: "לא הוערך",
    notShown: "לא מופיע בקורות החיים",
    unverified: "(לא נמצא בקורות החיים ציטוט שמאמת זאת)",
    noteEnd: ".",
    injection: {
      resume: "סימן אזהרה: טקסט שנראה כמו הוראות למערכת סינון מבוססת בינה מלאכותית הוסר מקורות החיים",
      jobDescription: "סימן אזהרה: טקסט שנראה כמו הוראות למערכת סינון מבוססת בינה מלאכותית הוסר מתיאור המשרה",
      both: "סימן אזהרה: טקסט שנראה כמו הוראות למערכת סינון מבוססת בינה מלאכותית הוסר מקורות החיים ומתיאור המשרה",
    },
  },

  results: {
    contentNote:
      "תוכן הניתוח שלמטה כתוב באנגלית. ציטוטים מקורות החיים ומתיאור המשרה מוצגים בדיוק כפי שנכתבו.",
    injectionNotice:
      "חלק מהטקסט נראה כמו הוראות שמיועדות למערכת בינה מלאכותית, ולכן הוא לא נכלל בניתוח. אם זה היה תוכן רגיל של קורות חיים, ייתכן שהציון לא משקף אותו.",
    tabsLabel: "פרטי הניתוח",
    tabs: {
      fit: "חוזקות ופערים",
      edits: "שיפורים לקורות החיים",
      interview: "הכנה לראיון",
    },
    strengths: "חוזקות",
    gaps: "פערים שכדאי לסגור",
    noStrengths: "לא ניתן היה לאשר חוזקות מתוך קורות החיים עבור התפקיד הזה.",
    noGaps: "קורות החיים שלך עונים על כל הדרישות שמצאנו.",
    bulletsTitle: "סעיפים מנוסחים מחדש",
    bulletsLede: "כל סעיף מנסח מחדש משהו שכבר מופיע בקורות החיים שלך, בהתאמה למשרה הזו.",
    noBullets: "לא ניתן היה לנסח מחדש סעיפים על סמך עובדות מקורות החיים בלבד.",
    basedOn: "על סמך:",
    suggestions: "הצעות",
    keywordsTitle: "מילות מפתח מתיאור המשרה",
    keywordsLede: "כדאי להוסיף אותן רק במקומות שבהם הן מתארות את הניסיון שלך באמת.",
    questionsTitle: "שאלות שכדאי להתכונן אליהן",
    questionsLede: "על סמך דרישות המשרה והפערים בקורות החיים שלך.",
    noQuestions: "לא נוצרו שאלות ראיון עבור הניתוח הזה.",
    sourceRetrieved: "ממאגר השאלות שלנו",
    sourceGenerated: "נכתבה במיוחד לתפקיד",
  },

  actions: {
    copy: "העתקה",
    copied: "הועתק",
    copyFailed: "ההעתקה נכשלה",
    copyBullet: "העתקת הסעיף: {text}",
    copyAll: "העתקת הכול",
    copiedAll: { one: "הועתק סעיף אחד", other: "הועתקו {count} סעיפים" },
    copyAllLabel: { one: "העתקת הסעיף המנוסח", other: "העתקת כל {count} הסעיפים המנוסחים" },
    download: "הורדת הדוח",
    downloading: "מכינים PDF…",
    downloaded: "הדוח הורד",
    downloadFailed: "לא ניתן היה ליצור את ה-PDF",
  },

  disclaimer:
    "הציונים משקפים את מה שמופיע בקורות החיים שלך, לא את היכולות שלך בפועל. כדאי לבדוק כל הצעה לפני שמשתמשים בה.",

  report: {
    brand: "AI RESUME COPILOT",
    title: "דוח התאמת קורות חיים",
    subject: "ניתוח קורות חיים מ-AI Resume Copilot",
    generated: "הופק ב-{date}",
    matchScore: "ציון התאמה",
    breakdownTitle: "פירוט הדרישות",
    breakdownLede: "איך כל דרישה בתיאור המשרה נתמכת על ידי קורות החיים שלך.",
    improvementTitle: "הצעות לשיפור קורות החיים",
    interviewTitle: "הכנה לראיון",
    interviewLede: "שאלות שכדאי להתכונן אליהן, על סמך דרישות המשרה והפערים בקורות החיים שלך.",
    aboutTitle: "על הדוח הזה",
    footer: "AI Resume Copilot · דוח התאמת קורות חיים",
    page: "עמוד {page} מתוך {pages}",
  },
};

export default he;
