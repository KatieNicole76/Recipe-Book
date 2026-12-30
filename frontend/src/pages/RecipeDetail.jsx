import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useGoBack } from '../hooks/useGoBack';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Calendar, ChevronLeft, ShoppingCart, ExternalLink, Video, Plus } from 'lucide-react';
import { apiFetchJson } from '../api';
import { queryKeys } from '../queryKeys';
import { useAuth } from '../context/AuthContext';
import { unitConversion, pluralizeUnit } from '../utils/UnitConversion';
import { deleteRecipe, saveRecipeCopy, isTiktokUrl } from '../utils/recipeApi';
import AddToMealPlanModal from '../components/AddToMealPlanModal';
import AddToShoppingListModal from '../components/AddToShoppingListModal';
import OptionsModal from '../components/OptionsModal';
import ConfirmModal from '../components/ConfirmModal';
import ErrorText from '../components/ErrorText';
import SwipePages from '../components/SwipePages';
import VideoPlayerModal from '../components/VideoPlayerModal';
import HoverIcon from '../components/HoverIcon';
import { HEADER_ICON_BUTTON_CLASSES } from '../components/PageHeader';
import OptionsIcon from '../assets/options.svg';
import OptionsIconDarker from '../assets/options-darker.svg';

function RecipeDetail() {
  const { id } = useParams();
  return <RecipeDetailPage key={id} />;
}

function RecipeDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { username } = useAuth();
  const [showAddToList, setShowAddToList] = useState(false);
  const [showAddToMealPlan, setShowAddToMealPlan] = useState(false);
  const [showVideoModal, setShowVideoModal] = useState(false);
  const [showOptionsModal, setShowOptionsModal] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  const [showSaveModal, setShowSaveModal] = useState(false);
  const [saveCopyError, setSaveCopyError] = useState(null);

  const { data: recipe, isPending, isError } = useQuery({
    queryKey: queryKeys.recipe(id),
    queryFn: () => apiFetchJson(`/api/recipes/${id}/`),
  });

  const handleBack = useGoBack('/');

  const handleDelete = async () => {
    setDeleteError(null);
    try {
      await deleteRecipe(id);
      queryClient.removeQueries({ queryKey: queryKeys.recipe(id) });
      queryClient.invalidateQueries({ queryKey: queryKeys.recipes });
      queryClient.invalidateQueries({ queryKey: queryKeys.browseRecipes });
      handleBack();
    } catch (err) {
      setDeleteError(err.message);
    }
  };

  const handleSaveAsIs = async () => {
    setSaveCopyError(null);
    try {
      const saved = await saveRecipeCopy(id);
      queryClient.invalidateQueries({ queryKey: queryKeys.recipes });
      navigate(`/recipe/${saved.id}`, { replace: true });
    } catch (err) {
      setSaveCopyError(err.message);
    }
  };

  if (isError) {
    return (
      <div className="min-h-screen bg-beige flex items-center justify-center">
        <p className="text-blue text-body-1">Recipe not found</p>
      </div>
    );
  }

  if (isPending) {
    return (
      <div className="min-h-screen bg-beige flex items-center justify-center">
        <p className="text-blue text-body-1">Loading...</p>
      </div>
    );
  }

  const steps = (recipe.steps || '').split('\n').filter((s) => s.trim());
  const allTags = [recipe.recipe_type, ...(recipe.tags || [])];
  const isOwner = recipe.owner === username;
  const ownerLabel = recipe.owner?.startsWith('demo_') ? 'Demo User' : recipe.owner;

  const ingredientsList = (
    <ul className="ml-4 mr-2 flex flex-col gap-2 list-disc list-outside">
      {recipe.ingredients?.map((ing) => (
        <li key={ing.id} className="text-dark-green text-body-1">
          <span className="text-h4">
            {unitConversion(ing.amount)} {pluralizeUnit(ing.unit, ing.amount)}
          </span><span> </span>
          {ing.name}
          {ing.notes ? ` (${ing.notes})` : ''}
        </li>
      ))}
    </ul>
  );

  const directionsList = (
    <ol className="flex flex-col gap-2 mx-2">
      {steps.map((step, i) => (
        <li key={i} className="flex gap-1 items-start">
          <span className="shrink-0 w-3 h-3 pt-px pl-px rounded-full bg-blue
           text-beige text-body-2 leading-none flex items-center justify-center">
            {i + 1}
          </span>
          <p className="text-dark-green text-body-1">{step}</p>
        </li>
      ))}
    </ol>
  );

  return (
    <div className="min-h-screen w-full">
      <header className={`relative border-b-4 border-green ${recipe.image ? '' : 'bg-green'}`}>
        {recipe.image && (
          <img
            src={recipe.image}
            alt={recipe.title}
            className="block w-full min-h-[36vh] max-h-[50vh] object-cover"
          />
        )}

        <button
          type="button"
          onClick={handleBack}
          aria-label="Back"
          className={`absolute top-2 left-1 ${HEADER_ICON_BUTTON_CLASSES}`}
        >
          <ChevronLeft size={12} className="text-beige" />
        </button>

        <div
          className={recipe.image
            ? 'absolute inset-x-0 bottom-0 pt-10 pb-3 bg-linear-to-t from-black/85 via-black/60 to-transparent'
            : 'pt-7 pb-3'}
        >
          <h1 className="text-white text-h3 mx-2">{recipe.title}</h1>
          <div className="flex flex-wrap items-center gap-1 mb-2 ml-2">
            {allTags.map((tag, i) => (
              <span key={tag} className="text-white text-subtitle-1 flex items-center gap-1">
                {i > 0 && <span className="opacity-60">•</span>}
                {tag}
              </span>
            ))}
          </div>
          <div className="flex items-center justify-end gap-1 mr-2">
            {isOwner && (
              <>
                <button
                  type="button"
                  onClick={() => setShowAddToList(true)}
                  aria-label="Add to shopping list"
                  className="btn-icon bg-blue hover:bg-blue-dark rounded-full cursor-pointer"
                >
                  <ShoppingCart size={16} className="text-beige" />
                </button>
                <button
                  type="button"
                  onClick={() => setShowAddToMealPlan(true)}
                  aria-label="Add to meal plan"
                  className="btn-icon bg-blue hover:bg-blue-dark rounded-full cursor-pointer"
                >
                  <Calendar size={16} className="text-beige" />
                </button>
                {recipe.source_url && (
                  <a
                    href={recipe.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label="View source"
                    className="btn-icon bg-blue hover:bg-blue-dark rounded-full cursor-pointer"
                  >
                    <ExternalLink size={16} className="text-beige" />
                  </a>
                )}
                {(recipe.video || (recipe.source_url && isTiktokUrl(recipe.source_url))) && (
                  <button
                    type="button"
                    onClick={() => setShowVideoModal(true)}
                    aria-label="Play video"
                    className="btn-icon bg-blue hover:bg-blue-dark rounded-full cursor-pointer"
                  >
                    <Video size={16} className="text-beige" />
                  </button>
                )}
              </>
            )}
            {isOwner ? (
              <button
                type="button"
                onClick={() => setShowOptionsModal(true)}
                aria-label="Recipe options"
                className="btn-icon group cursor-pointer"
              >
                <HoverIcon src={OptionsIcon} hoverSrc={OptionsIconDarker} imgClassName="w-full h-full" />
              </button>
            ) : (
              <>
                <span className="text-white text-subtitle-1 truncate mr-auto ml-2">
                  From {ownerLabel}'s Cookbook
                </span>
                {(recipe.video || (recipe.source_url && isTiktokUrl(recipe.source_url))) && (
                  <button
                    type="button"
                    onClick={() => setShowVideoModal(true)}
                    aria-label="Play video"
                    className="btn-icon bg-blue hover:bg-blue-dark rounded-full cursor-pointer"
                  >
                    <Video size={16} className="text-beige" />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setShowSaveModal(true)}
                  aria-label="Save"
                  className="btn-icon bg-blue hover:bg-blue-dark rounded-full cursor-pointer"
                >
                  <Plus size={16} className="text-beige" />
                </button>
              </>
            )}
          </div>
        </div>
      </header>
      <div className="h-1.5 bg-linear-to-b from-black/30 to-transparent" />

      <main>
        <ErrorText>{saveCopyError}</ErrorText>
        <SwipePages
          pages={[
            { label: 'Ingredients', content: ingredientsList },
            { label: 'Directions', content: directionsList },
          ]}
        />
      </main>

      {showAddToList && (
        <AddToShoppingListModal
          onClose={() => setShowAddToList(false)}
          ingredients={recipe.ingredients || []}
          recipeId={recipe.id}
        />
      )}

      {showAddToMealPlan && (
        <AddToMealPlanModal
          onClose={() => setShowAddToMealPlan(false)}
          recipeId={recipe.id}
        />
      )}

      {showVideoModal && (
        <VideoPlayerModal
          videoUrl={recipe.video}
          sourceUrl={recipe.source_url}
          onClose={() => setShowVideoModal(false)}
        />
      )}

      <OptionsModal
        open={showOptionsModal}
        onClose={() => setShowOptionsModal(false)}
        title="Recipe Options"
        options={[
          { label: 'Edit', onClick: () => navigate(`/recipe/${id}/edit`) },
          {
            label: 'Delete',
            destructive: true,
            onClick: () => {
              setShowOptionsModal(false);
              setShowDeleteConfirm(true);
            },
          },
        ]}
      />

      <OptionsModal
        open={showSaveModal}
        onClose={() => setShowSaveModal(false)}
        title="Save Recipe"
        options={[
          { label: 'Save to your cookbook', onClick: handleSaveAsIs },
          { label: 'Edit first', onClick: () => navigate(`/recipe/${id}/save-edit`) },
        ]}
      />

      <ConfirmModal
        open={showDeleteConfirm}
        onClose={() => setShowDeleteConfirm(false)}
        title="Delete Recipe"
        message="Are you sure you want to delete this recipe?"
        confirmLabel="Delete"
        onConfirm={handleDelete}
        error={deleteError}
      />
    </div>
  );
}

export default RecipeDetail;