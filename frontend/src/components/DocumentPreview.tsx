import { useEffect, useState } from 'react';
import { getDocumentBytes, isGoogleReauthRequired } from '../services/document';
import { authorize } from '../services/googleClient';

interface DocumentDetailProps {
  documentId: string;
  onClose?: () => void;
}

export default function DocumentPreview({
  documentId,
  onClose,
}: DocumentDetailProps) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [documentContent, setDocumentContent] = useState<Blob | string | Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!documentId) {
      setLoading(false);
      setError(null);
      setDocumentContent(null);
      setPreviewUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev);
        return null;
      });
      return;
    }

    let mounted = true;
    let objectUrl: string | null = null;

    setLoading(true);
    setError(null);
    setDocumentContent(null);
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });

    async function getDocumentPreview() {
      try {
        const docBytes = await getDocumentBytes(documentId);
        if (!mounted) return;

        objectUrl = URL.createObjectURL(docBytes);
        sessionStorage.removeItem('google_oauth_return_to');
        setPreviewUrl(objectUrl);
        setDocumentContent(docBytes);
      } catch (err: any) {
        if (!mounted) return;

        if (isGoogleReauthRequired(err)) {
          try {
            const authData = await authorize();
            const authUrl =
              typeof authData === 'string'
                ? authData
                : authData?.auth_url || authData?.authorization_url || authData?.url;

            if (authUrl) {
              sessionStorage.setItem(
                'google_oauth_return_to',
                window.location.pathname + window.location.search
              );
              window.location.assign(authUrl);
              return;
            }
          } catch {
            if (mounted) {
              setError('Failed to start Google authorization');
            }
            return;
          }
        }

        setError(err?.message || 'Failed to load preview');
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    getDocumentPreview();

    return () => {
      mounted = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [documentId]);

  if (loading) {
    return (<div className="flex flex-1 min-h-0 w-full items-center justify-center p-4">
      <div className="mt-6 text-center text-gray-500">
        <p className="p-1">Loading document preview ...</p>
      </div>
    </div>)
  }

  if (error) {
    return (
      <div className="p-4 text-red-500 space-y-2">
        <p>{error}</p>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="text-sm underline text-gray-700"
          >
            Close
          </button>
        )}
      </div>
    );
  }

  if (!documentContent) {
    return (
      <div className="flex flex-1 min-h-0 w-full items-center justify-center p-4">
        <div className="mt-6 text-center text-gray-500">
          <p>The file cannot be previewed</p>
        </div>
      </div>
    );
  }

  if (documentContent instanceof Blob && previewUrl) {
    return (
      <div className="flex flex-col w-full max-w-none h-[calc(100vh-8rem)] max-h-[85vh] bg-white rounded-lg overflow-hidden">
        
        <div className="relative flex-1 min-h-0 w-full overflow-hidden">
          <iframe
            src={previewUrl}
            title={`Document ${documentId} Preview`}
            className="block w-full h-full border-0"
          />
        </div>
      </div>
    );
  }

  if (typeof documentContent === 'string') {
    return (
      <div className="p-4 bg-gray-900 text-green-400 font-mono text-sm rounded-lg w-full max-h-[75vh] overflow-auto whitespace-pre-wrap">
        {documentContent}
      </div>
    );
  }

  if (typeof documentContent === 'object') {
    const filePath =
      'file_path' in documentContent && typeof documentContent.file_path === 'string'
        ? documentContent.file_path
        : null;

    return (
      <div className="flex flex-col w-full h-[calc(100vh-8rem)] max-h-[85vh] p-4 bg-white rounded-lg overflow-hidden space-y-3">
        <h3 className="shrink-0 font-semibold text-gray-700 border-b pb-2">
          Extracted Document Data
        </h3>
        {filePath ? (
          <div className="relative flex-1 min-h-0 w-full overflow-hidden">
            <iframe
              src={filePath}
              title="Document Preview"
              className="block w-full h-full border-0"
              allow="autoplay"
            />
          </div>
        ) : (
          <pre className="flex-1 min-h-0 text-xs bg-gray-50 p-3 rounded overflow-auto">
            {JSON.stringify(documentContent, null, 2)}
          </pre>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-1 min-h-0 w-full items-center justify-center p-4">
      <div className="mt-6 text-center text-gray-500">
        <p>The file cannot be previewed</p>
      </div>
    </div>
  );
}