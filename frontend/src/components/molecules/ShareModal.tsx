'use client';

import { useTranslations } from 'next-intl';
import { Modal } from '@/components/molecules/Modal';
import { ShareActions } from '@/components/molecules/ShareActions';
import { useAuthStore } from '@/store/useAuthStore';

interface ShareModalProps {
  isOpen: boolean;
  onClose: () => void;
  shareUrl: string;
}

export function ShareModal({ isOpen, onClose, shareUrl }: ShareModalProps) {
  const t = useTranslations('Share');
  const user = useAuthStore(s => s.user);

  return (
    <Modal isOpen={isOpen} onClose={onClose} maxWidth="max-w-lg" title={t('title')}>
      <div className="space-y-5 p-6">
        <p className="text-muted-foreground text-sm leading-relaxed">
          {t('description')} {user?.is_public ? t('named', { username: user.username }) : t('anonymous')}
        </p>
        <ShareActions url={shareUrl} text={t('message')} />
      </div>
    </Modal>
  );
}
