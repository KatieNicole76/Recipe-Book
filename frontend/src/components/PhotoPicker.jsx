import { useRef } from 'react';

function PhotoPicker({ file, hasExisting = false, onChange, onCrop }) {
  const inputRef = useRef(null);

  const handleChange = (e) => {
    const selected = e.target.files[0];
    if (selected) onChange(selected);
  };

  return (
    <div className="flex flex-row gap-1 items-center">
      <input ref={inputRef} type="file" accept="image/*" onChange={handleChange} className="hidden" />
      <button
        type="button"
        onClick={() => inputRef.current.click()}
        className="btn-xs bg-blue hover:bg-blue-dark text-beige rounded-xl cursor-pointer"
      >
        Choose
      </button>
      {onCrop && (
        <button
          type="button"
          onClick={onCrop}
          className="btn-xs border border-blue text-blue hover:bg-white/50 rounded-xl cursor-pointer"
        >
          Crop
        </button>
      )}
      {(file || !hasExisting) && (
        <p className="text-dark-green text-body-2 opacity-70 truncate max-w-[200px]">
          {file ? file.name : 'No photo selected'}
        </p>
      )}
    </div>
  );
}

export default PhotoPicker;
