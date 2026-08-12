// Settings page component

import { ModelList } from './ModelList';
import { GeneralSettings } from './GeneralSettings';
import { PromptEditor } from './PromptEditor';

export function SettingsPage() {
  return (
    <div className="flex-1 h-[calc(100vh-36px)] bg-dark-200 overflow-y-auto">
      <div className="max-w-4xl mx-auto p-6 space-y-8">
        <h1 className="text-xl font-semibold text-gray-100">设置</h1>

        {/* Model Queue */}
        <section className="bg-dark-100 rounded-xl border border-dark-500 p-4">
          <ModelList />
        </section>

        {/* General Settings */}
        <section className="bg-dark-100 rounded-xl border border-dark-500 p-4">
          <GeneralSettings />
        </section>

        {/* Prompt Editor */}
        <section className="bg-dark-100 rounded-xl border border-dark-500 p-4">
          <PromptEditor />
        </section>
      </div>
    </div>
  );
}
