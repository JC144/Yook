// The lock covers the revision check and the synchronous storage mutation.
// Keep the v1 key readable, including old drafts without revision or sourceId.
const key = "yook.story-editor.v1";
const copies = key + ".conflict.";
const backup = key + ".backup";
const selection = key + ".slot";
const pending = key + ".pending";
const revision = raw => raw && (JSON.parse(raw).revision ?? raw);

export class DraftStore {
    #base = null;
    #copy = null;

    async open() {
        // A reload can cancel a queued lock request. Replay only this tab's
        // pending snapshot with the same revision check as any other edit.
        const interrupted = JSON.parse(sessionStorage.getItem(pending));
        if (interrupted) {
            this.#base = interrupted.base;
            await this.#commit(interrupted);
            this.#copy = null;
        }
        const raw = localStorage.getItem(key);
        this.#base = revision(raw);
        return JSON.parse(raw);
    }

    get stale() {
        return this.#base !== revision(localStorage.getItem(key));
    }

    select(slot) {
        try { sessionStorage.setItem(selection, String(slot)); } catch {}
    }

    selected() {
        try { return sessionStorage.getItem(selection); } catch { return null; }
    }

    save({story, sourceId}, previous) {
        const draft = {story, sourceId, revision: crypto.randomUUID()};
        // Carry a requested backup across rapid edits until its write runs.
        const queued = JSON.parse(sessionStorage.getItem(pending));
        const edit = {draft, previous: previous ?? queued?.previous, base: this.#base};
        sessionStorage.setItem(pending, JSON.stringify(edit));
        return this.#commit({...edit, previous});
    }

    #commit({draft, previous}) {
        return navigator.locks.request(key, () => {
            const shared = !this.stale && !this.#copy;
            if (!shared) {
                // A project reload racing a different tab must also retain
                // the draft being replaced without taking over its backup.
                if (previous) {
                    localStorage.setItem(copies + crypto.randomUUID(),
                        JSON.stringify({...JSON.parse(previous), saved: Date.now()}));
                }
                this.#copy ??= copies + draft.revision;
                localStorage.setItem(this.#copy, JSON.stringify({...draft, saved: Date.now()}));
            } else {
                if (previous) localStorage.setItem(backup, previous);
                localStorage.setItem(key, JSON.stringify(draft));
                this.#base = draft.revision;
            }
            const latest = JSON.parse(sessionStorage.getItem(pending));
            if (latest?.draft.revision === draft.revision) sessionStorage.removeItem(pending);
            else if (latest) {
                if (latest.previous === previous) delete latest.previous;
                sessionStorage.setItem(pending, JSON.stringify({...latest, base:this.#base}));
            }
            return shared;
        });
    }

    versions() {
        return Object.keys(localStorage).filter(k => k.startsWith(copies)).map(id => ({
            id, saved: JSON.parse(localStorage.getItem(id)).saved
        })).sort((a, b) => b.saved - a.saved);
    }

    hasBackup() { return Boolean(localStorage.getItem(backup)); }
    read(id = backup) { return JSON.parse(localStorage.getItem(id)); }
}
