const FIELD = 'p-1 text-body-2 rounded-lg bg-white motion-safe:animate-pulse';

function IngredientPlaceholder() {
  return (
    <div aria-hidden="true" className="pb-3">
      <div className="flex gap-1 items-center mb-1 mt-2">
        <div className={`${FIELD} w-8`}>&nbsp;</div>
        <div className={`${FIELD} w-20`}>&nbsp;</div>
      </div>
      <div className={`${FIELD} mb-1`}>&nbsp;</div>
      <div className={FIELD}>&nbsp;</div>
    </div>
  );
}

export default IngredientPlaceholder;
