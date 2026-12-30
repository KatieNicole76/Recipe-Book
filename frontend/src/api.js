import { getStorageItem, setStorageItem, removeStorageItem } from './utils/safeStorage';

const BASE_URL = import.meta.env.VITE_API_URL;

function unreachableMessage() {
  if (import.meta.env.DEV) {
    return `Can't reach the backend at ${BASE_URL}. Make sure Django is running (python manage.py runserver), then try again`;
  }
  if (!navigator.onLine) return "You're offline. Check your internet connection and try again";
  return "Can't reach the Recipe Book server. Check your internet connection, or try again in a minute";
}

/**
 * fetch() against the backend, with a readable error when no response comes
 * back at all (server down, offline, blocked). Browsers only report that as
 * a vague TypeError such as "Failed to fetch". Cancelled requests still
 * throw their usual AbortError.
 */
export async function serverFetch(path, options) {
  try {
    return await fetch(`${BASE_URL}${path}`, options);
  } catch (err) {
    if (err instanceof TypeError) throw new Error(unreachableMessage(), { cause: err });
    throw err;
  }
}

export async function apiFetch(path, options = {}) {
  let accessToken = getStorageItem('access_token');

  const doFetch = (token) =>
    serverFetch(path, {
      ...options,
      headers: {
        ...options.headers,
        Authorization: `Bearer ${token}`,
      },
    });

  let response = await doFetch(accessToken);

  if (response.status === 401) {
    const refreshToken = getStorageItem('refresh_token');
    const refreshResponse = await serverFetch('/api/token/refresh/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh: refreshToken }),
    });

    if (refreshResponse.ok) {
      const { access } = await refreshResponse.json();
      setStorageItem('access_token', access);
      response = await doFetch(access);
    } else {
      removeStorageItem('access_token');
      removeStorageItem('refresh_token');
      removeStorageItem('username');
      window.location.href = '/login';
    }
  }

  return response;
}

/**
 * Convenience wrapper for GET requests used as React Query queryFns —
 * throws on a non-ok response (so it surfaces as a query error) and
 * returns the parsed JSON body.
 */
export async function apiFetchJson(path) {
  const response = await apiFetch(path);
  if (!response.ok) {
    throw new Error(`Request to ${path} failed (status ${response.status})`);
  }
  return response.json();
}
