import { useId, useRef, useState } from 'react';
import { useModalA11y } from '../hooks/useModalA11y';
import { FULL_CROP, isFullCrop, moveCrop, resizeCrop } from '../utils/cropBox';

const CORNERS = [
  { label: 'Top left corner', fromLeft: true, fromTop: true, className: 'top-0 left-0 border-t-4 border-l-4 cursor-nwse-resize' },
  { label: 'Top right corner', fromLeft: false, fromTop: true, className: 'top-0 right-0 border-t-4 border-r-4 cursor-nesw-resize' },
  { label: 'Bottom left corner', fromLeft: true, fromTop: false, className: 'bottom-0 left-0 border-b-4 border-l-4 cursor-nesw-resize' },
  { label: 'Bottom right corner', fromLeft: false, fromTop: false, className: 'bottom-0 right-0 border-b-4 border-r-4 cursor-nwse-resize' },
];

const KEY_STEP = 0.02;
const ARROW_KEYS = {
  ArrowLeft: [-KEY_STEP, 0],
  ArrowRight: [KEY_STEP, 0],
  ArrowUp: [0, -KEY_STEP],
  ArrowDown: [0, KEY_STEP],
};

function adjustCrop(box, corner, dx, dy) {
  return corner ? resizeCrop(box, corner, dx, dy) : moveCrop(box, dx, dy);
}

function PhotoCropModal({ src, initialCrop, onCrop, onClose }) {
  const [box, setBox] = useState(initialCrop || FULL_CROP);
  const [naturalSize, setNaturalSize] = useState(null);
  const frameRef = useRef(null);
  const dragRef = useRef(null);
  const titleId = useId();
  const panelRef = useModalA11y(true, onClose);

  const startDrag = (e, corner = null) => {
    e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = { corner, box, startX: e.clientX, startY: e.clientY };
  };

  const drag = (e) => {
    if (!dragRef.current) return;
    const { corner, box: startBox, startX, startY } = dragRef.current;
    const frame = frameRef.current.getBoundingClientRect();
    setBox(adjustCrop(startBox, corner, (e.clientX - startX) / frame.width, (e.clientY - startY) / frame.height));
  };

  const endDrag = () => {
    dragRef.current = null;
  };

  const handleKeyDown = (e, corner = null) => {
    const step = ARROW_KEYS[e.key];
    if (!step) return;
    e.preventDefault();
    e.stopPropagation();
    setBox((current) => adjustCrop(current, corner, ...step));
  };

  const handleCrop = () => {
    const aspectRatio = (box.width * naturalSize.width) / (box.height * naturalSize.height);
    onCrop(isFullCrop(box) ? null : { ...box, aspectRatio });
  };

  return (
    <div className="fixed inset-0 p-1 bg-black/50 flex items-center justify-center z-50">
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className="bg-beige rounded-xl p-2 w-full max-w-[480px] outline-none"
      >
        <h2 id={titleId} className="text-dark-green text-h3 mb-2">Crop Photo</h2>

        <div
          ref={frameRef}
          onPointerMove={drag}
          onPointerUp={endDrag}
          onPointerCancel={endDrag}
          className="relative mx-auto w-fit overflow-hidden touch-none select-none"
        >
          <img
            src={src}
            alt=""
            draggable={false}
            onLoad={(e) => setNaturalSize({ width: e.target.naturalWidth, height: e.target.naturalHeight })}
            className="block max-w-full max-h-[55vh]"
          />
          <div
            role="group"
            aria-label="Crop area"
            tabIndex={0}
            onPointerDown={(e) => startDrag(e)}
            onKeyDown={(e) => handleKeyDown(e)}
            className="absolute border border-white cursor-move shadow-[0_0_0_9999px_rgba(0,0,0,0.6)]"
            style={{
              left: `${box.x * 100}%`,
              top: `${box.y * 100}%`,
              width: `${box.width * 100}%`,
              height: `${box.height * 100}%`,
            }}
          >
            {CORNERS.map((corner) => (
              <button
                key={corner.label}
                type="button"
                aria-label={corner.label}
                onPointerDown={(e) => startDrag(e, corner)}
                onKeyDown={(e) => handleKeyDown(e, corner)}
                className={`absolute w-4 h-4 border-white touch-none ${corner.className}`}
              />
            ))}
          </div>
        </div>

        <div className="flex justify-center mt-1 mb-2">
          <button
            type="button"
            onClick={() => setBox(FULL_CROP)}
            disabled={isFullCrop(box)}
            className="btn-sm text-blue rounded-full cursor-pointer hover:bg-white/50 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Reset
          </button>
        </div>

        <button
          type="button"
          onClick={handleCrop}
          disabled={!naturalSize}
          className="w-full btn bg-blue hover:bg-blue-dark text-beige rounded-full cursor-pointer disabled:opacity-50"
        >
          Crop
        </button>
        <button
          type="button"
          onClick={onClose}
          className="w-full btn-sm text-blue rounded-full mt-1 cursor-pointer hover:bg-white/50"
        >
          Cancel
        </button>
      </div>
    </div>
  );
}

export default PhotoCropModal;
