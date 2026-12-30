import { apiFetch, serverFetch } from '../api';
import { parseErrorOrThrow } from './userApi';

export async function submitAccountRequest(data) {
  const response = await serverFetch('/api/account-requests/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (response.status === 429) throw new Error('Too many requests from this connection. Try again later');
  await parseErrorOrThrow(response, 'Could not request an account');
  return response.json();
}

export async function fetchPendingAccounts() {
  const response = await apiFetch('/api/account-requests/pending/');
  await parseErrorOrThrow(response, 'Could not load pending accounts');
  return response.json();
}

export async function approveAccountRequest(id) {
  const response = await apiFetch(`/api/account-requests/${id}/approve/`, { method: 'POST' });
  await parseErrorOrThrow(response, 'Could not approve this account');
}

export async function denyAccountRequest(id) {
  const response = await apiFetch(`/api/account-requests/${id}/deny/`, { method: 'DELETE' });
  await parseErrorOrThrow(response, 'Could not deny this account');
}
