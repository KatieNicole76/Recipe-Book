from django.urls import path
from . import views
from . import meal_plan

urlpatterns = [
    path('meal-plan/', meal_plan.meal_plan_list, name='meal-plan-list'),
    path('meal-plan/add/', meal_plan.meal_plan_add, name='meal-plan-add'),
    path('meal-plan/<int:pk>/update/', meal_plan.meal_plan_update, name='meal-plan-update'),
    path('meal-plan/<int:pk>/delete/', meal_plan.meal_plan_delete, name='meal-plan-delete'),
    path('extract/', views.extract_recipe, name='extract-recipe'),
    path('extract-url/', views.extract_recipe_from_url_view, name='extract-recipe-url'),
    path('extract-prompt/', views.extract_recipe_from_prompt_view, name='extract-recipe-prompt'),
    path('save/', views.save_recipe, name='save-recipe'),
    path('tags/', views.TagListCreateView.as_view(), name='tag-list-create'),
    path('tags/<int:pk>/', views.TagDetailView.as_view(), name='tag-detail'),
    path('', views.RecipeListView.as_view(), name='recipe-list'),
    path('browse/', views.BrowseRecipeListView.as_view(), name='recipe-browse'),
    path('<int:recipe_id>/save-copy/', views.save_recipe_copy, name='save-recipe-copy'),
    path('shopping-lists/', views.ShoppingListListCreateView.as_view(), name='shopping-list-list-create'),
    path('shopping-lists/<int:pk>/', views.shopping_list_delete, name='shopping-list-delete'),
    path('shopping-lists/<int:pk>/clear-all/', views.shopping_list_clear_all, name='shopping-list-clear-all'),
    path('shopping-lists/<int:pk>/clear-checked/', views.shopping_list_clear_checked, name='shopping-list-clear-checked'),
    path('shopping-lists/<int:pk>/items/', views.shopping_list_add_item, name='shopping-list-add-item'),
    path('shopping-lists/<int:pk>/add-ingredients/', views.shopping_list_add_ingredients, name='shopping-list-add-ingredients'),
    path('shopping-list-items/<int:item_pk>/', views.shopping_list_item_toggle, name='shopping-list-item-toggle'),
    path('<int:pk>/', views.RecipeDetailView.as_view(), name='recipe-detail'),
    path('<int:pk>/update/', views.update_recipe, name='update-recipe'),
    path('<int:pk>/delete/', views.delete_recipe, name='delete-recipe'),
    path('<int:pk>/link-source/', views.link_source, name='link-source'),
    path('tiktok-preview/', views.tiktok_preview, name='tiktok-preview'),
]