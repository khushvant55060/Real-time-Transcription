import { useState } from 'react';
import { Link } from 'react-router-dom';

import { ListenBar } from '../../components/ListenBar';
import { useAuth } from '../../lib/auth';

/** Type, paste, or hear text without a recording. */
export function StudioPage() {
  const [text, setText] = useState('');
  const auth = useAuth();
  const settings = auth.state.status === 'authenticated' ? auth.state.user.settings : {};
  const defaultVoice = typeof settings.voice === 'string' ? settings.voice : 'marin';
  const defaultSpeed = typeof settings.speed === 'number' ? settings.speed : 1;
  return (
    <main id="main" className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <Link to="/library" className="text-sm font-semibold text-teal">
        Library
      </Link>
      <h1 className="mt-4 font-serif text-4xl font-normal">Hear text</h1>
      <p className="mt-2 text-muted">
        Type or paste words and listen. Nothing on this page is saved. The voice reads the text as
        written.
      </p>
      <label className="mt-6 block text-sm font-medium" htmlFor="studio-text">
        Text
        <textarea
          id="studio-text"
          className="mt-1 min-h-40 w-full rounded-xl border border-line-strong bg-card px-3 py-2 font-normal"
          value={text}
          maxLength={20000}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      <p className="mt-2 text-sm text-muted">{text.length} characters</p>
      <ListenBar text={text} defaultVoice={defaultVoice} defaultSpeed={defaultSpeed} />
    </main>
  );
}
