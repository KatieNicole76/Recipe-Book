import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import ErrorText from '../components/ErrorText';

const SECONDARY_BUTTON_CLASSES = `flex-1 text-center whitespace-nowrap border border-blue text-blue hover:bg-white/50
  text-body-2 py-1 rounded-full font-bold cursor-pointer disabled:opacity-50`;

function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const { login, loginDemo } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      await login(username, password);
      navigate('/');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleTryDemo = async () => {
    setError(null);
    setDemoLoading(true);
    try {
      await loginDemo();
      navigate('/');
    } catch (err) {
      setError(err.message);
    } finally {
      setDemoLoading(false);
    }
  };

  return (  
    <div className="flex items-center justify-center font-mono h-screen m-2">
      <form
        onSubmit={handleSubmit}
        className=""
      >
        <h1 className="text-blue text-h1 mb-6">Recipe Book</h1>

        <label htmlFor='username' className="text-dark-green text-body-1 mb-2">Username</label>
        <input
          type="text"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          className="w-full p-2 text-body-1 rounded-lg bg-white box-border mb-4 mt-1"
          autoFocus
          id="username"
          autoComplete="username"
          autoCapitalize="none"
        />

        <label htmlFor='password' className="text-dark-green text-body-1 mb-2">Password</label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full p-2 text-body-1 rounded-lg bg-white box-border mb-4 mt-1"
          id="password"
          autoComplete="current-password"
        />

        <ErrorText>{error ? `${error}. Call Katie if you need help.` : null}</ErrorText>

        <button
          type="submit"
          disabled={loading}
          className="w-full bg-blue hover:bg-blue-dark text-beige text-body-1 py-1 rounded-full font-bold mt-3 mb-2 cursor-pointer disabled:opacity-50"
        >
          {loading ? 'Logging in...' : 'Log In'}
        </button>

        <div className="flex gap-1 mb-3">
          <Link to="/request-account" className={SECONDARY_BUTTON_CLASSES}>
            New Account
          </Link>

          <button
            type="button"
            onClick={handleTryDemo}
            disabled={demoLoading}
            className={SECONDARY_BUTTON_CLASSES}
          >
            {demoLoading ? 'Starting...' : 'Try the Demo'}
          </button>
        </div>
      </form>
    </div>
  );
}

export default LoginPage;