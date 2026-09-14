import { GoogleAuthProvider } from '@/providers/GoogleAuthProvider';

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return <GoogleAuthProvider>{children}</GoogleAuthProvider>;
}
