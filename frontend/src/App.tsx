import './App.css';
import ClientPage from './components/ClientsPage';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

const queryClient = new QueryClient();

function App() {
  return (
    <>
      <QueryClientProvider client={queryClient}>
        <ClientPage />
      </QueryClientProvider>
    </>
  );
}

export default App;
