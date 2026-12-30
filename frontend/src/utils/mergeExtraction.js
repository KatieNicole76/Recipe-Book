import { roundAmount } from './UnitConversion';

const INGREDIENT_FIELDS = ['name', 'amount', 'unit', 'notes'];

const isSame = (a, b) => (a ?? '') === (b ?? '');
const normalize = (text) => (text || '').trim().toLowerCase();
const isSameText = (a, b) => normalize(a) === normalize(b);

const keepEdit = (mine, base, theirs) => (isSame(mine, base) ? theirs : mine);

function mergeSteps(mine, base, theirs) {
  if (isSame(mine, base)) return theirs;
  if (!theirs.startsWith(base)) return mine;
  const added = theirs.slice(base.length).replace(/^\n+/, '');
  if (!added) return mine;
  return mine ? `${mine.replace(/\n$/, '')}\n${added}` : added;
}

function mergeTags(mine, base, theirs) {
  const has = (tags, tag) => tags.some((t) => isSameText(t, tag));
  const kept = theirs.filter((tag) => has(mine, tag) || !has(base, tag));
  const added = mine.filter((tag) => !has(base, tag) && !has(kept, tag));
  return [...kept, ...added];
}

const toIngredient = (ing) => ({
  name: ing.name,
  amount: roundAmount(ing.amount),
  unit: ing.unit || '',
  notes: ing.notes || '',
});

const isEdited = (row) => row._removed || INGREDIENT_FIELDS.some((f) => !isSame(row[f], row._base[f]));

function mergeRow(row, theirs) {
  const merged = { ...row, _base: theirs };
  for (const field of INGREDIENT_FIELDS) {
    merged[field] = keepEdit(row[field], row._base[field], theirs[field]);
  }
  return merged;
}

function mergeIngredients(rows, incoming, rowCount) {
  const extracted = rows.filter((row) => row._base);
  const added = rows.filter((row) => !row._base);
  const theirs = incoming.filter((ing) => ing?.name).map(toIngredient);
  const unused = new Set(extracted);

  const matches = theirs.map((ing, i) => {
    const candidates = [extracted[i], ...extracted];
    const match = candidates.find((row) => row && unused.has(row) && isSameText(row._base.name, ing.name));
    unused.delete(match);
    return match;
  });

  let nextRow = rowCount;
  const merged = theirs.map((ing, i) => {
    let row = matches[i];
    if (!row && unused.has(extracted[i]) && !isEdited(extracted[i])) {
      row = extracted[i];
      unused.delete(row);
    }
    return row ? mergeRow(row, ing) : { ...ing, _key: extractedRowKey(nextRow++), _base: ing };
  });

  return {
    ingredients: [...merged, ...[...unused].filter(isEdited), ...added],
    rowCount: nextRow,
  };
}

export const extractedRowKey = (index) => `extracted-${index}`;

export function mergeExtraction(form, incoming) {
  const base = form._base || {};
  const merged = { ...form, _base: incoming };

  for (const field of ['title', 'recipe_type', 'source_url']) {
    if (field in incoming) merged[field] = keepEdit(form[field], base[field], incoming[field]);
  }
  if ('image_url' in incoming) merged.image_url = incoming.image_url;
  if ('steps' in incoming) merged.steps = mergeSteps(form.steps || '', base.steps || '', incoming.steps || '');
  if ('tags' in incoming) merged.tags = mergeTags(form.tags || [], base.tags || [], incoming.tags || []);
  if ('ingredients' in incoming) {
    const { ingredients, rowCount } = mergeIngredients(
      form.ingredients || [], incoming.ingredients || [], form._rowCount || 0
    );
    merged.ingredients = ingredients;
    merged._rowCount = rowCount;
  }
  return merged;
}
