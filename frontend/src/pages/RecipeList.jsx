import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiFetchJson } from '../api';
import { queryKeys } from '../queryKeys';
import { fetchPendingAccounts } from '../utils/accountRequestApi';
import { useAuth } from '../context/AuthContext';
import { Link, useNavigate } from 'react-router-dom';
import { Calendar } from 'lucide-react';
import OptionsModal from '../components/OptionsModal';
import HoverIcon from '../components/HoverIcon';
import RecipeGrid from '../components/RecipeGrid';
import DemoTip from '../components/DemoTip';
import InstallPrompt from '../components/InstallPrompt';
import Book from '../assets/book.png';
import BookDarker from '../assets/book-darker.png';
import Shopping from '../assets/shopping.png';
import ShoppingDarker from '../assets/shopping-darker.png';
import Plus from '../assets/plus.png';
import PlusDarker from '../assets/plus-darker.png';
import AccountIcon from '../assets/account.svg';
import AccountIconDarker from '../assets/account-darker.svg';

function RecipeList() {
  const [showAccountModal, setShowAccountModal] = useState(false);
  const { username, logout, isSuperuser, isDemo } = useAuth();
  const navigate = useNavigate();

  const { data: recipes = [] } = useQuery({
    queryKey: queryKeys.recipes,
    queryFn: () => apiFetchJson('/api/recipes/'),
  });

  const { data: pendingAccounts = [] } = useQuery({
    queryKey: queryKeys.pendingAccounts,
    queryFn: fetchPendingAccounts,
    enabled: isSuperuser,
  });

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div>
      <InstallPrompt />

      <DemoTip>
        Demo Mode: This account and its data are temporary.
      </DemoTip>

      <div className="flex flex-row justify-between items-start">
        <h1 className="text-dark-green text-h2 mt-3 ml-1">
          {isDemo ? 'Demo User' : username}'s <br /> Recipe Book
        </h1>
        <button
          type="button"
          onClick={() => setShowAccountModal(true)}
          aria-label="Account"
          className="group w-[32px] h-[32px] mt-3 mr-1 shrink-0 cursor-pointer"
        >
          <HoverIcon src={AccountIcon} hoverSrc={AccountIconDarker} imgClassName="w-full h-full" />
        </button>
      </div>

      <OptionsModal
        open={showAccountModal}
        onClose={() => setShowAccountModal(false)}
        title="Account"
        options={[
          ...(isSuperuser
            ? [
                {
                  label: `Pending Accounts (${pendingAccounts.length})`,
                  onClick: () => navigate('/admin/pending-accounts'),
                },
                { label: 'Add User', onClick: () => navigate('/admin/users/new') },
                { label: 'Modify User', onClick: () => navigate('/admin/users') },
              ]
            : []),
          { label: 'Edit Recipe Tags', onClick: () => navigate('/tags/edit') },
          { label: 'Logout', onClick: handleLogout, destructive: true },
        ]}
      />

      <div className="flex flex-row gap-3 mt-5 mb-3 ml-1">
        <Link to="/browse" aria-label="Recipe Book" className="group">
          <HoverIcon src={Book} hoverSrc={BookDarker} imgClassName="max-h-[40px]" />
        </Link>
        <Link to="/shopping-list" aria-label="Shopping List" className="group">
          <HoverIcon src={Shopping} hoverSrc={ShoppingDarker} imgClassName="max-h-[40px]" />
        </Link>
        <Link
          to="/meal-plan"
          aria-label="Meal Planning"
          className="bg-blue hover:bg-blue-dark rounded-full flex items-center justify-center w-[40px] h-[40px] shrink-0"
        >
          <Calendar size={20} className="text-beige" />
        </Link>
        <Link to="/add-recipe" aria-label="Add Recipe" className="group">
          <HoverIcon src={Plus} hoverSrc={PlusDarker} imgClassName="max-h-[40px]" />
        </Link>
      </div>

      <RecipeGrid recipes={recipes} storageKey="home" />
    </div>
  );
}

export default RecipeList;