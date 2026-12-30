import { useState } from 'react';
import { useRecipeExtraction } from '../hooks/useRecipeExtraction';
import ErrorText from './ErrorText';

function PromptExtractForm({ onExtracted, onProgress }) {
  const [prompt, setPrompt] = useState('');
  const { extract, loading, error } = useRecipeExtraction({
    onProgress,
    onExtracted,
    fallbackError: 'Could not turn that into a recipe',
  });

  const handleSubmit = async () => {
    if (!prompt.trim()) return;
    await extract('/api/recipes/extract-prompt/', {
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt }),
    });
  };

  return (
    <div className="mb-5 flex flex-col">
      <textarea
        placeholder="Add 1 egg and 4 cups of flour and mix together, then bake"
        aria-label="Describe your recipe"
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        rows={6}
        maxLength={5000}
        className="w-full p-1 rounded-lg bg-white box-border text-body-1 placeholder:text-gray-400 mt-2 resize-y"
      />

      <ErrorText>{error}</ErrorText>

      <button
        onClick={handleSubmit}
        disabled={!prompt.trim() || loading}
        title={!prompt.trim() ? 'Describe your recipe first' : undefined}
        className="block mt-4 bg-blue hover:bg-blue-dark text-beige text-body-1 px-2 py-1 mb-2 rounded-full
          cursor-pointer disabled:opacity-50"
      >
        {loading ? 'Building recipe...' : 'Create Recipe'}
      </button>
    </div>
  );
}

export default PromptExtractForm;
