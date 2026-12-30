import { useState, useRef, useEffect } from 'react';
import { useRecipeExtraction } from '../hooks/useRecipeExtraction';
import PhotoPicker from './PhotoPicker';
import ErrorText from './ErrorText';

function PhotoExtractForm({ onExtracted, onProgress }) {
  const [image, setImage] = useState(null);
  const [preview, setPreview] = useState(null);
  const { extract, loading, error, setError } = useRecipeExtraction({
    onProgress,
    onExtracted,
    fallbackError: 'Extraction failed',
  });
  const objectUrlRef = useRef(null);

  const handleFileChange = (file) => {
    if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
    const url = URL.createObjectURL(file);
    objectUrlRef.current = url;
    setImage(file);
    setPreview(url);
    setError(null);
  };

  useEffect(() => {
    return () => {
      if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
    };
  }, []);

  const handleSubmit = async () => {
    if (!image) return;
    const formData = new FormData();
    formData.append('image', image);
    await extract('/api/recipes/extract/', { body: formData }, image);
  };

  return (
    <div className="mb-5">
      <div className="mt-2">
        <PhotoPicker file={image} onChange={handleFileChange} />
      </div>

      <div className="flex flex-col justify-center items-center">
        {preview && (
          <img
            src={preview}
            alt={image ? `Selected photo: ${image.name}` : 'Recipe photo preview'}
            className="mt-4 max-w-[200px] rounded-lg block"
          />
        )}

        <ErrorText>{error}</ErrorText>

        <button
          onClick={handleSubmit}
          disabled={!image || loading}
          title={!image ? 'Choose a photo first' : undefined}
          className="block mt-4 bg-blue hover:bg-blue-dark text-beige text-body-1 px-2 py-1 mb-2 rounded-full
            cursor-pointer disabled:opacity-50 w-full"
        >
          {loading ? 'Extracting...' : 'Extract Recipe'}
        </button>
      </div>
    </div>
  );
}

export default PhotoExtractForm;
