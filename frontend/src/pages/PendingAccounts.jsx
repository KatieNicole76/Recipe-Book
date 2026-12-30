import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import ConfirmModal from '../components/ConfirmModal';
import ErrorText from '../components/ErrorText';
import PageHeader from '../components/PageHeader';
import { queryKeys } from '../queryKeys';
import { approveAccountRequest, denyAccountRequest, fetchPendingAccounts } from '../utils/accountRequestApi';

function PendingAccounts() {
  const queryClient = useQueryClient();
  const [denying, setDenying] = useState(null);
  const [approvingId, setApprovingId] = useState(null);
  const [approveError, setApproveError] = useState(null);
  const [denyError, setDenyError] = useState(null);
  const { data: requests = [], isPending, isError, error } = useQuery({
    queryKey: queryKeys.pendingAccounts,
    queryFn: fetchPendingAccounts,
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: queryKeys.pendingAccounts });
    queryClient.invalidateQueries({ queryKey: queryKeys.users });
  };

  const handleApprove = async (id) => {
    setApproveError(null);
    setApprovingId(id);
    try {
      await approveAccountRequest(id);
    } catch (err) {
      setApproveError(err.message);
    } finally {
      setApprovingId(null);
      refresh();
    }
  };

  const handleDeny = async () => {
    setDenyError(null);
    try {
      await denyAccountRequest(denying.id);
      setDenying(null);
    } catch (err) {
      setDenyError(err.message);
    } finally {
      refresh();
    }
  };

  const closeDeny = () => {
    setDenying(null);
    setDenyError(null);
  };

  return (
    <div className="m-1">
      <PageHeader title="Pending Accounts" backTo="/" />
      <p className="text-dark-green text-body-1 mb-3">
        Only approve someone if the code they gave you matches the one here.
      </p>

      <ErrorText>{isError ? error.message : approveError}</ErrorText>

      {isPending && <p className="text-dark-green text-body-1 text-center">Loading...</p>}
      {!isPending && !isError && requests.length === 0 && (
        <p className="text-dark-green text-body-1 text-center mt-5">No pending accounts.</p>
      )}

      <div className="flex flex-col gap-2">
        {requests.map((request) => (
          <div key={request.id} className="bg-white rounded-lg p-2 text-dark-green">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-h4 break-words">{request.name}</p>
                <p className="text-body-2 break-all">Username: {request.username}</p>
                <p className="text-body-2">Requested {new Date(request.created_at).toLocaleString()}</p>
              </div>
              <p className="text-h3 text-blue shrink-0" aria-label={`Code ${request.code}`}>{request.code}</p>
            </div>

            {request.username_taken && (
              <ErrorText>This username is taken. Deny it and ask them to pick another.</ErrorText>
            )}

            <div className="flex gap-1 mt-2">
              <button
                type="button"
                onClick={() => handleApprove(request.id)}
                disabled={approvingId !== null || request.username_taken}
                aria-label={`Approve ${request.name}`}
                className="flex-1 bg-blue hover:bg-blue-dark text-beige text-body-1 py-1 rounded-full font-bold cursor-pointer disabled:opacity-50"
              >
                {approvingId === request.id ? 'Approving...' : 'Approve'}
              </button>
              <button
                type="button"
                onClick={() => setDenying(request)}
                disabled={approvingId !== null}
                aria-label={`Deny ${request.name}`}
                className="flex-1 border border-danger text-danger text-body-1 py-1 rounded-full font-bold cursor-pointer disabled:opacity-50"
              >
                Deny
              </button>
            </div>
          </div>
        ))}
      </div>

      <ConfirmModal
        open={denying !== null}
        onClose={closeDeny}
        title="Deny Account"
        message={`Deny and delete the request from "${denying?.name}"?`}
        confirmLabel="Deny"
        onConfirm={handleDeny}
        error={denyError}
      />
    </div>
  );
}

export default PendingAccounts;
