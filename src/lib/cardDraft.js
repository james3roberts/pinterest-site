// Keeps a card's picture and links on this device until the Pin is posted or skipped.
function run(mode, action) {
  return new Promise((resolve) => {
    try {
      const open = indexedDB.open("jrc-drafts", 1);
      open.onupgradeneeded = () => open.result.createObjectStore("cards");
      open.onerror = () => resolve(null);
      open.onsuccess = () => {
        const db = open.result;
        const transaction = db.transaction("cards", mode);
        const request = action(transaction.objectStore("cards"));
        transaction.oncomplete = () => { db.close(); resolve(request.result ?? null); };
        transaction.onerror = transaction.onabort = () => { db.close(); resolve(null); };
      };
    } catch {
      resolve(null);
    }
  });
}

export const loadDraft = (key) => run("readonly", (store) => store.get(key));
export const saveDraft = (key, draft) => run("readwrite", (store) => store.put(draft, key));
export const clearDraft = (key) => run("readwrite", (store) => store.delete(key));
