import { useState } from 'react';
import { Check, Pencil, Trash2, X } from 'lucide-react';
import ErrorText from './ErrorText';

const ICON_BUTTON = 'shrink-0 cursor-pointer px-1 disabled:opacity-50';

function TagRow({ tag, onRename, onDelete }) {
  const [draft, setDraft] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const stopEditing = () => {
    setDraft(null);
    setError(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const name = draft.trim();
    if (!name || name === tag.name) {
      stopEditing();
      return;
    }
    setSaving(true);
    const problem = await onRename(tag, name);
    setSaving(false);
    if (problem) setError(problem);
    else stopEditing();
  };

  if (draft === null) {
    return (
      <li className="flex items-center gap-1">
        <span className="flex-1 min-w-0 break-words p-1 text-body-2 rounded-lg bg-white text-dark-green">{tag.name}</span>
        <button type="button" onClick={() => setDraft(tag.name)} aria-label={`Edit ${tag.name}`} className={`${ICON_BUTTON} text-blue`}>
          <Pencil size={20} />
        </button>
        <button type="button" onClick={() => onDelete(tag)} aria-label={`Delete ${tag.name}`} className={`${ICON_BUTTON} text-danger`}>
          <Trash2 size={20} />
        </button>
      </li>
    );
  }

  return (
    <li>
      <form onSubmit={handleSubmit} className="flex items-center gap-1">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Escape') stopEditing(); }}
          maxLength={50}
          aria-label={`New name for ${tag.name}`}
          autoFocus
          className="flex-1 min-w-0 p-1 text-body-2 rounded-lg bg-white box-border text-dark-green"
        />
        <button type="submit" disabled={saving} aria-label="Save tag" className={`${ICON_BUTTON} text-blue`}>
          <Check size={20} />
        </button>
        <button type="button" onClick={stopEditing} disabled={saving} aria-label="Cancel editing" className={`${ICON_BUTTON} text-dark-green`}>
          <X size={20} />
        </button>
      </form>
      <ErrorText>{error}</ErrorText>
    </li>
  );
}

export default TagRow;
