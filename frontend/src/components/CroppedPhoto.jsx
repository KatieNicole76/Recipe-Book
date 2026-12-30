function CroppedPhoto({ src, alt, crop, fillSquare = false }) {
  const { x, y, width, height, aspectRatio } = crop;
  const fillClass = aspectRatio >= 1 ? 'h-full' : 'w-full';
  const frameClass = fillSquare
    ? `absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 ${fillClass}`
    : 'relative mx-auto w-15 rounded-lg mb-2';

  return (
    <div className={`overflow-hidden ${frameClass}`} style={{ aspectRatio }}>
      <img
        src={src}
        alt={alt}
        className="absolute max-w-none"
        style={{
          width: `${100 / width}%`,
          height: `${100 / height}%`,
          left: `${(-100 * x) / width}%`,
          top: `${(-100 * y) / height}%`,
        }}
      />
    </div>
  );
}

export default CroppedPhoto;
