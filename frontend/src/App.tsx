// App component - Main application entry point

import { TopBar } from './components/layout/TopBar';
import { Sidebar } from './components/layout/Sidebar';
import { MainContent } from './components/layout/MainContent';
import { ConfigPanel } from './components/layout/ConfigPanel';
import { SettingsPage } from './components/settings/SettingsPage';
import { HistoryPage } from './components/layout/HistoryPage';
import { useAppStore } from './store/appStore';

function App() {
  const currentPage = useAppStore((state) => state.currentPage);

  return (
    <div className="min-h-screen bg-dark-50">
      {/* Top Bar */}
      <TopBar />

      {/* Main Container */}
      <div className="flex" style={{ marginTop: '36px' }}>
        {/* Sidebar */}
        <Sidebar />

        {/* Main Content */}
        {currentPage === 'settings' ? (
          <SettingsPage />
        ) : currentPage === 'history' ? (
          <HistoryPage />
        ) : (
          <MainContent />
        )}

        {/* Config Panel */}
        <ConfigPanel />
      </div>
    </div>
  );
}

export default App;
