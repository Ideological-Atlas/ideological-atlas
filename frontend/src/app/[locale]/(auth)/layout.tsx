import { GoogleAuthProvider } from '@/providers/GoogleAuthProvider';
import { NO_INDEX } from '@/lib/seo';

export const metadata = NO_INDEX;

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return <GoogleAuthProvider>{children}</GoogleAuthProvider>;
}
