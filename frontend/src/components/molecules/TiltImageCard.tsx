'use client';

import { motion } from 'framer-motion';
import Image from 'next/image';
import { Link } from '@/components/atoms/SmartLink';

interface TiltImageCardProps {
  href: string;
  imageSrc: string;
  imageAlt: string;
  linkLabel: string;
}

export function TiltImageCard({ href, imageSrc, imageAlt, linkLabel }: TiltImageCardProps) {
  return (
    <Link
      href={href}
      aria-label={linkLabel}
      className="group focus-visible:outline-primary relative hidden aspect-[4/3] w-full cursor-pointer overflow-hidden rounded-2xl shadow-2xl focus-visible:outline-2 focus-visible:outline-offset-4 lg:block lg:w-1/2"
    >
      <motion.div
        initial={false}
        animate={{ opacity: 1, scale: 1, rotate: 0 }}
        whileHover={{ scale: 1.02 }}
        transition={{ duration: 0.6, type: 'spring', bounce: 0.3 }}
        className="relative h-full w-full"
      >
        <div className="hero-image-transition relative h-full w-full">
          <Image
            src={imageSrc}
            alt={imageAlt}
            fill
            sizes="(min-width: 1536px) 568px, (min-width: 1280px) calc((100vw - 416px) / 2), (min-width: 1024px) calc((100vw - 256px) / 2), 100vw"
            className="object-cover"
            priority
          />
        </div>
      </motion.div>
    </Link>
  );
}
