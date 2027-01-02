import { useCallback, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { updateCurrentUser } from '../api/authApi';
import { getApiError } from '../utils/apiError';

const PHOTO_SIZE = 256;

/** Crops the image to a small square JPEG, so it is quick to store and load. */
const shrinkPhoto = (file) =>
  new Promise((resolve, reject) => {
    const image = new Image();
    const source = URL.createObjectURL(file);
    image.onload = () => {
      const side = Math.min(image.width, image.height);
      const canvas = document.createElement('canvas');
      canvas.width = PHOTO_SIZE;
      canvas.height = PHOTO_SIZE;
      const context = canvas.getContext('2d');
      context.fillStyle = '#ffffff';
      context.fillRect(0, 0, PHOTO_SIZE, PHOTO_SIZE);
      context.drawImage(
        image, (image.width - side) / 2, (image.height - side) / 2, side, side, 0, 0, PHOTO_SIZE, PHOTO_SIZE
      );
      URL.revokeObjectURL(source);
      resolve(canvas.toDataURL('image/jpeg', 0.85));
    };
    image.onerror = () => {
      URL.revokeObjectURL(source);
      reject(new Error('unreadable image'));
    };
    image.src = source;
  });

/** The signed-in user's profile photo, saved in their account. */
const useProfilePhoto = () => {
  const { currentUser, setCurrentUser } = useAuth();
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');

  const savePhoto = useCallback(async (photo) => {
    try {
      setCurrentUser(await updateCurrentUser({ photo }));
    } catch (err) {
      setUploadError(getApiError(err, 'Could not save the photo. Please try again.'));
    }
  }, [setCurrentUser]);

  const handlePhotoChange = useCallback(async (e) => {
    const file = e.target.files?.[0];
    e.target.value = ''; // So the same file can be chosen again.
    if (!file) return;

    setUploadError('');
    setUploading(true);
    try {
      await savePhoto(await shrinkPhoto(file));
    } catch {
      setUploadError('This image could not be read. Please use a JPG, PNG or WEBP file.');
    } finally {
      setUploading(false);
    }
  }, [savePhoto]);

  const removePhoto = useCallback(() => {
    setUploadError('');
    return savePhoto('');
  }, [savePhoto]);

  return { photoUrl: currentUser?.photo || null, uploading, uploadError, handlePhotoChange, removePhoto };
};

export default useProfilePhoto;
