import { Routes, Route } from 'react-router-dom';
import LoginPage from './pages/Login.jsx';
import DemoEntry from './pages/DemoEntry.jsx';
import RecipeList from './pages/RecipeList.jsx';
import ProtectedRoute from './components/ProtectedRoute.jsx';
import SuperuserRoute from './components/SuperuserRoute.jsx';
import AddRecipe from './pages/AddRecipe.jsx';
import RecipeDetail from './pages/RecipeDetail';
import EditRecipe from './pages/EditRecipe.jsx';
import Browse from './pages/Browse.jsx';
import SaveRecipeCopy from './pages/SaveRecipeCopy.jsx';
import ShoppingList from './pages/ShoppingList.jsx';
import AddUser from './pages/AddUser.jsx';
import UserList from './pages/UserList.jsx';
import EditUser from './pages/EditUser.jsx';
import PendingAccounts from './pages/PendingAccounts.jsx';
import RequestAccount from './pages/RequestAccount.jsx';
import EditTags from './pages/EditTags.jsx';
import MealPlan from './pages/MealPlan.jsx';
import MealPlanAddRecipes from './pages/MealPlanAddRecipes.jsx';
import ScrollRestoration from './components/ScrollRestoration.jsx';

function App() {
  return (
    <>
    <ScrollRestoration />
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/request-account" element={<RequestAccount />} />
      <Route path="/demo" element={<DemoEntry />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <RecipeList />
          </ProtectedRoute>
        }
      />
      <Route
        path="/add-recipe"
        element={
          <ProtectedRoute>
            <AddRecipe />
          </ProtectedRoute>
        }
      />
      <Route
        path="/recipe/:id"
        element={
          <ProtectedRoute>
            <RecipeDetail />
          </ProtectedRoute>
        }
      />
      <Route
        path="/recipe/:id/edit"
        element={
          <ProtectedRoute>
            <EditRecipe />
          </ProtectedRoute>
        }
      />
      <Route
        path="/recipe/:id/save-edit"
        element={
          <ProtectedRoute>
            <SaveRecipeCopy />
          </ProtectedRoute>
        }
      />
      <Route
        path="/browse"
        element={
          <ProtectedRoute>
            <Browse />
          </ProtectedRoute>
        }
      />
      <Route
        path="/shopping-list"
        element={
          <ProtectedRoute>
            <ShoppingList />
          </ProtectedRoute>
        }
      />
      <Route
        path="/meal-plan"
        element={
          <ProtectedRoute>
            <MealPlan />
          </ProtectedRoute>
        }
      />
      <Route
        path="/meal-plan/add"
        element={
          <ProtectedRoute>
            <MealPlanAddRecipes />
          </ProtectedRoute>
        }
      />
      <Route
        path="/tags/edit"
        element={
          <ProtectedRoute>
            <EditTags />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/users/new"
        element={
          <SuperuserRoute>
            <AddUser />
          </SuperuserRoute>
        }
      />
      <Route
        path="/admin/users"
        element={
          <SuperuserRoute>
            <UserList />
          </SuperuserRoute>
        }
      />
      <Route
        path="/admin/pending-accounts"
        element={
          <SuperuserRoute>
            <PendingAccounts />
          </SuperuserRoute>
        }
      />
      <Route
        path="/admin/users/:id/edit"
        element={
          <SuperuserRoute>
            <EditUser />
          </SuperuserRoute>
        }
      />
    </Routes>
    </>
  );
}

export default App;