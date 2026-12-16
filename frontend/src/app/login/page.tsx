'use client';
import {useEffect, useState, type FormEvent} from 'react';
import {useRouter} from 'next/navigation';
import {errorMessage, request, session} from '@/lib/browser';

export default function Login() {
  const router = useRouter();
  const [signupAvailable, setSignupAvailable] = useState(false);
  useEffect(() => {
    let active = true;
    session().then(value => { if (active) setSignupAvailable(value.signup_available); })
      .catch(() => {});
    return () => { active = false; };
  }, []);
  const [signup, setSignup] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function go(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setError('');
    setBusy(true);
    try {
      await request('/_allauth/browser/v1/auth/' + (signup ? 'signup' : 'login'), 'POST', data);
      router.push('/account');
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  return <><section className="intro"><h1>{signup ? 'Create an account' : 'Sign in'}</h1></section>
    <form className="editor" onSubmit={go}>
      <label>Username<input name="username" autoComplete="username" required /></label>
      {signup && <label>Email<input name="email" type="email" autoComplete="email" required /></label>}
      <label>Password<input name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'} required /></label>
      <p role="alert" className="error">{error}</p>
      <div className="actions"><button disabled={busy}>{busy ? 'Sending…' : signup ? 'Create account' : 'Sign in'}</button>
      {signupAvailable && <button type="button" onClick={() => {setSignup(!signup);setError('');}}>{signup ? 'Use an existing account' : 'Create an account'}</button>}</div>
    </form></>;
}
