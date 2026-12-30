import { useEffect, useRef, useState } from 'react';
import { extractRecipe } from '../utils/recipeApi';

export function useRecipeExtraction({ onProgress, onExtracted, fallbackError }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const controllerRef = useRef(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const extract = async (path, options, imageFile = null) => {
    const controller = new AbortController();
    controllerRef.current = controller;
    setLoading(true);
    setError(null);
    onProgress({ message: 'Getting started...', recipe: {}, imageFile });

    try {
      const recipe = await extractRecipe(path, { ...options, signal: controller.signal }, {
        onProgress: (progress) => {
          if (!controller.signal.aborted) onProgress({ ...progress, imageFile });
        },
        fallbackError,
      });
      if (!controller.signal.aborted) onExtracted(recipe);
    } catch (err) {
      if (controller.signal.aborted) return;
      setError(err.message);
      onProgress(null, err.message);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  };

  return { extract, loading, error, setError };
}
