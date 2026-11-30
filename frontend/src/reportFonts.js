// Arimo (SIL Open Font License 1.1, via @expo-google-fonts/arimo): covers
// Hebrew as well as Latin, and shares Helvetica's metrics, so a report set in
// it keeps the same layout. Vite emits the files as separate assets; they're
// fetched only when a report contains text the built-in PDF font can't show.
// The font license ships with the site: public/licenses/Arimo-OFL-1.1.txt.
import regularUrl from "@expo-google-fonts/arimo/400Regular/Arimo_400Regular.ttf?url";
import boldUrl from "@expo-google-fonts/arimo/700Bold/Arimo_700Bold.ttf?url";
import italicUrl from "@expo-google-fonts/arimo/400Regular_Italic/Arimo_400Regular_Italic.ttf?url";

const FILES = { normal: regularUrl, bold: boldUrl, italic: italicUrl };

async function fetchBase64(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Font request failed (${response.status})`);
  const bytes = new Uint8Array(await response.arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(binary);
}

let cached = null;

// Resolves to { normal, bold, italic } base64 TTF data, fetched once per page.
export function loadUnicodeFonts() {
  if (!cached) {
    cached = Promise.all(
      Object.entries(FILES).map(async ([style, url]) => [style, await fetchBase64(url)]),
    ).then(Object.fromEntries);
    cached.catch(() => {
      cached = null; // allow a retry after a network failure
    });
  }
  return cached;
}
