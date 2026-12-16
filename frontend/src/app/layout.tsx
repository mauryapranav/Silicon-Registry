import Link from 'next/link';
import {connection} from 'next/server';
import '@fontsource-variable/jetbrains-mono/index.css';
import '@fontsource-variable/work-sans/index.css';
import DesktopBar from '@/components/desktop-bar';
import './style.css';

export const metadata = {title: 'Silicon Registry', description: 'Community Linux hardware compatibility reports'};
export default async function Layout({children}: Readonly<{children: React.ReactNode}>) {
  await connection();
  const demo = process.env.REGISTRY_DEMO_DATA === 'True';
  return <html lang="en"><body>
    <a className="skip" href="#main">Skip to content</a>
    <DesktopBar/>
    {demo && <div className="demo-banner">Demonstration catalog · Hardware and test outcomes are fictional. <Link href="/compare?showcase=1&distribution=Ubuntu+24.04">Open sample comparison</Link></div>}
    <main className="shell" id="main">{children}</main>
    <footer className="shell">Community reports describe tested configurations. Results vary by hardware and Linux version.</footer>
  </body></html>;
}
