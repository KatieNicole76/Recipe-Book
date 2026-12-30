import { useState } from 'react';
import { Link } from 'react-router-dom';
import ErrorText from '../components/ErrorText';
import PageHeader from '../components/PageHeader';
import { submitAccountRequest } from '../utils/accountRequestApi';

const FIELDS = [
  { key: 'name', label: 'Your name', type: 'text', autoComplete: 'name', maxLength: 100 },
  { key: 'username', label: 'Username', type: 'text', autoComplete: 'username', autoCapitalize: 'none', maxLength: 150 },
  { key: 'password', label: 'Password (at least 8 characters)', type: 'password', autoComplete: 'new-password', maxLength: 128 },
  { key: 'confirmPassword', label: 'Confirm password', type: 'password', autoComplete: 'new-password', maxLength: 128 },
];

function RequestAccount() {
  const [values, setValues] = useState({ name: '', username: '', password: '', confirmPassword: '' });
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    if (values.password !== values.confirmPassword) {
      setError("Passwords don't match");
      return;
    }

    setSubmitting(true);
    try {
      const { name, username, password } = values;
      await submitAccountRequest({ name, username, password });
      setSent(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (sent) {
    return (
      <div className="m-2 text-center text-dark-green">
        <h1 className="text-h2 mt-6 mb-3">Request sent</h1>
        <p className="text-body-1 mb-4">You can log in once Katie approves your account.</p>
        <Link to="/login" className="text-blue text-body-1 underline">Back to log in</Link>
      </div>
    );
  }

  return (
    <div className="m-1">
      <PageHeader title="New Account" backTo="/login" />
      <p className="text-dark-green text-body-1 mb-3">
        Katie has to approve new accounts.
      </p>

      <form onSubmit={handleSubmit}>
        {FIELDS.map(({ key, label, ...inputProps }) => (
          <div key={key} className="mb-2">
            <label htmlFor={`request-${key}`} className="block mb-0.5 ml-0.5 text-body-2 text-dark-green">{label}</label>
            <input
              {...inputProps}
              id={`request-${key}`}
              value={values[key]}
              onChange={(e) => setValues((current) => ({ ...current, [key]: e.target.value }))}
              required
              className="w-full p-2 text-body-1 rounded-lg bg-white box-border"
            />
          </div>
        ))}

        <ErrorText>{error}</ErrorText>

        <button
          type="submit"
          disabled={submitting}
          className="w-full bg-blue hover:bg-blue-dark text-beige text-body-1 py-2 rounded-full font-bold my-3 cursor-pointer disabled:opacity-50"
        >
          {submitting ? 'Sending...' : 'Request an Account'}
        </button>
      </form>
    </div>
  );
}

export default RequestAccount;
