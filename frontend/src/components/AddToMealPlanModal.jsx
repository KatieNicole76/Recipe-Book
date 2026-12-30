import { useId, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import ErrorText from './ErrorText';
import { useModalA11y } from '../hooks/useModalA11y';
import { queryKeys } from '../queryKeys';
import { addToMealPlan } from '../utils/mealPlanApi';
import { toIsoDate } from '../utils/mealPlanDates';

function AddToMealPlanModal({ onClose, recipeId }) {
  const queryClient = useQueryClient();
  const [date, setDate] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const titleId = useId();
  const dateId = useId();
  const dateRef = useRef(null);
  const panelRef = useModalA11y(true, onClose);

  const handleSave = async () => {
    if (!dateRef.current.reportValidity()) return;
    setError(null);
    setSaving(true);
    try {
      await addToMealPlan([recipeId], date || null);
      queryClient.invalidateQueries({ queryKey: queryKeys.mealPlan });
      onClose();
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 p-1 bg-black/50 flex items-center justify-center z-50"
      onClick={onClose}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className="bg-beige rounded-xl p-2 w-full max-w-[320px] outline-none"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id={titleId} className="text-dark-green text-h3 mb-2">Add to Meal Plan</h2>

        <label htmlFor={dateId} className="block mb-0.5 ml-0.5 text-body-2 text-dark-green">Date (optional)</label>
        <input
          ref={dateRef}
          id={dateId}
          type="date"
          value={date}
          min={toIsoDate(new Date())}
          onChange={(e) => setDate(e.target.value)}
          className="w-full input-field min-h-5 text-dark-green mb-4"
        />

        <ErrorText>{error}</ErrorText>

        <button
          type="button"
          onClick={handleSave}
          disabled={saving}
          className="w-full btn bg-blue hover:bg-blue-dark text-beige rounded-full cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Save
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

export default AddToMealPlanModal;
