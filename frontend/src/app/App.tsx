import { GenesisMark, GenesisWordmark } from '../components/brand/GenesisMark';
import { BackendStatus } from '../features/system/BackendStatus';

export function App() {
  return (
    <main className="grid min-h-screen place-items-center bg-abyss-900 text-mist-100">
      <div className="flex flex-col items-center gap-6">
        <GenesisMark size={128} animated />
        <h1 className="text-5xl">
          <GenesisWordmark />
        </h1>
        <BackendStatus />
      </div>
    </main>
  );
}
