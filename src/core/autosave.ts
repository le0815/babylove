import { SAVE } from '../config/save';

export function startAutosave(
  save: () => void,
  doc: Document = document,
  page: Window = window,
): () => void {
  const interval = setInterval(() => {
    if (!doc.hidden) save();
  }, SAVE.autosaveMs);
  const onVisibility = () => {
    if (doc.hidden) save();
  };
  doc.addEventListener('visibilitychange', onVisibility);
  page.addEventListener('pagehide', save);
  return () => {
    clearInterval(interval);
    doc.removeEventListener('visibilitychange', onVisibility);
    page.removeEventListener('pagehide', save);
  };
}
