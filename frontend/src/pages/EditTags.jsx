import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../api';
import { queryKeys } from '../queryKeys';
import { useTags } from '../hooks/useTags';
import PageHeader from '../components/PageHeader';
import ConfirmModal from '../components/ConfirmModal';
import ErrorText from '../components/ErrorText';
import TagRow from '../components/TagRow';

async function sendTagChange(path, method, name) {
  try {
    const response = await apiFetch(`/api/recipes/tags/${path}`, {
      method,
      ...(name && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name }) }),
    });
    if (response.ok) return null;
    const problem = await response.json().catch(() => null);
    return problem?.name?.[0] || `Something went wrong (status ${response.status})`;
  } catch (err) {
    return err.message;
  }
}

function EditTags() {
  const queryClient = useQueryClient();
  const { data: tags = [], isPending, isError } = useTags();
  const [newName, setNewName] = useState('');
  const [adding, setAdding] = useState(false);
  const [addError, setAddError] = useState(null);
  const [tagToDelete, setTagToDelete] = useState(null);
  const [deleteError, setDeleteError] = useState(null);

  const refreshTags = () => queryClient.invalidateQueries({ queryKey: queryKeys.tags });

  const refreshTagsAndRecipes = () => {
    queryClient.invalidateQueries({ queryKey: queryKeys.recipes });
    queryClient.invalidateQueries({ queryKey: queryKeys.mealPlan });
    return refreshTags();
  };

  const handleAdd = async (e) => {
    e.preventDefault();
    const name = newName.trim();
    if (!name) return;
    setAdding(true);
    const problem = await sendTagChange('', 'POST', name);
    setAdding(false);
    setAddError(problem);
    if (problem) return;
    setNewName('');
    refreshTags();
  };

  const handleRename = async (tag, name) => {
    const problem = await sendTagChange(`${tag.id}/`, 'PATCH', name);
    if (!problem) await refreshTagsAndRecipes();
    return problem;
  };

  const closeDelete = () => {
    setTagToDelete(null);
    setDeleteError(null);
  };

  const handleDelete = async () => {
    const problem = await sendTagChange(`${tagToDelete.id}/`, 'DELETE');
    if (problem) {
      setDeleteError(problem);
      return;
    }
    refreshTagsAndRecipes();
    closeDelete();
  };

  return (
    <div className="m-1">
      <PageHeader title="Edit Recipe Tags" backTo="/" />

      <form onSubmit={handleAdd} className="flex gap-1">
        <input
          type="text"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          maxLength={50}
          placeholder="New tag name"
          aria-label="New tag name"
          className="flex-1 min-w-0 p-1 text-body-2 rounded-lg bg-white box-border text-dark-green placeholder:text-gray-400"
        />
        <button
          type="submit"
          disabled={adding || !newName.trim()}
          className="bg-blue hover:bg-blue-dark text-beige px-3 rounded-lg cursor-pointer text-body-2 disabled:opacity-50"
        >
          Add
        </button>
      </form>
      <ErrorText>{addError}</ErrorText>

      <ErrorText>{isError ? 'Could not load your tags' : null}</ErrorText>
      {!isPending && !isError && tags.length === 0 && (
        <p className="text-dark-green text-body-1 text-center mt-8">No tags yet.</p>
      ) : (
        <div className="flex flex-col gap-1 mt-3">
          {tags.map((tag) => (
            <div key={tag.id} className="flex items-center gap-1">
              <input
                type="text"
                value={tag.name}
                disabled
                className="flex-1 input-field-sm text-dark-green"
              />
              <button
                type="button"
                onClick={() => setTagToDelete(tag)}
                aria-label={`Delete ${tag.name}`}
                className="shrink-0 text-danger cursor-pointer px-2"
              >
                <Trash2 size={20} />
              </button>
            </div>
          ))}
        </div>
      )}
      <ul className="flex flex-col gap-1 mt-3">
        {tags.map((tag) => (
          <TagRow key={tag.id} tag={tag} onRename={handleRename} onDelete={setTagToDelete} />
        ))}
      </ul>

      <ConfirmModal
        open={tagToDelete != null}
        onClose={closeDelete}
        title="Delete Tag"
        message={`Are you sure you want to delete "${tagToDelete?.name}"? It will also be removed from your recipes.`}
        confirmLabel="Delete"
        onConfirm={handleDelete}
        error={deleteError}
      />
    </div>
  );
}

export default EditTags;
