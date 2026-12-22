import { z } from 'zod';
import { AppearanceEnum } from '@/lib/client/models/AppearanceEnum';

export const profileSchema = z.object({
  username: z
    .string()
    .min(1, 'required')
    .max(150, 'max_length')
    .regex(/^[\w.@+-]+$/, 'invalid_username_format'),
  first_name: z.string().max(150, 'max_length'),
  last_name: z.string().max(150, 'max_length'),
  bio: z.string().max(1000, 'max_length'),
  appearance: z.enum(AppearanceEnum),
  preferred_language: z.enum(['es', 'en']),
  is_public: z.boolean(),
});

export const passwordSchema = z
  .object({
    current_password: z.string(),
    new_password: z.string().min(8, 'password_too_short').regex(/[0-9]/, 'password_numeric'),
    confirm_password: z.string(),
  })
  .refine(data => data.new_password === data.confirm_password, {
    message: 'password_mismatch',
    path: ['confirm_password'],
  });

export type ProfileSchema = z.infer<typeof profileSchema>;
export type PasswordSchema = z.infer<typeof passwordSchema>;
