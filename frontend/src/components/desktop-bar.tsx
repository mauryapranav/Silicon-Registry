'use client';

import Link from 'next/link';
import {usePathname} from 'next/navigation';
import {useEffect, useRef, useState} from 'react';
import {Terminal, Search, Clock3, UserRound} from 'lucide-react';

const workspaces = [
  ['Hardware', '/'], ['Compare', '/compare'], ['Groups', '/groups'],
  ['Contributors', '/contributors'], ['Contribute', '/contribute'],
];

export default function DesktopBar() {
  const path = usePathname();
  const dialog = useRef<HTMLDialogElement>(null);
  const [time, setTime] = useState('');
  useEffect(() => {
    const update = () => setTime(new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit', hour12:false}));
    update();
    const timer = setInterval(update, 10000);
    function shortcut(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        dialog.current?.showModal();
      }
    }
    window.addEventListener('keydown', shortcut);
    return () => {
      clearInterval(timer);
      window.removeEventListener('keydown', shortcut);
    };
  }, []);
  useEffect(() => { dialog.current?.close(); }, [path]);
  return <header>
    <div className="header">
      <Link href="/" className="brand"><Terminal size={19}/>Silicon Registry</Link>
      <nav aria-label="Main navigation">{workspaces.map(([label, href], index) => {
        const active = path === href || path.startsWith(href === '/' ? '/hardware/' : href + '/');
        return <Link key={href} href={href} aria-current={active ? 'page' : undefined}>
          <span>{index + 1}</span> {label}
        </Link>;
      })}</nav>
      <div className="tray">
        <button onClick={() => dialog.current?.showModal()} aria-label="Search hardware" aria-keyshortcuts="Control+k Meta+k"><Search size={15}/> <kbd>Ctrl K</kbd></button>
        <Link href="/account" aria-label="Account"><UserRound size={17}/></Link>
        <time><Clock3 size={14}/>{time}</time>
      </div>
    </div>
    <dialog ref={dialog} aria-label="Search hardware">
      <div className="titlebar">search.sh<button onClick={() => dialog.current?.close()}>Close</button></div>
      <form action="/" className="pad editor" onSubmit={() => dialog.current?.close()}>
        <label>Search hardware<input autoFocus name="q" placeholder="Manufacturer, model or SKU"/></label>
        <select name="kind" aria-label="Hardware type"><option value="machine">Computers</option><option value="component">Components</option></select>
        <button>Search</button>
      </form>
    </dialog>
  </header>;
}
