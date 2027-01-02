import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { MessageCircle } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import ChatWindow from './ChatWindow';

const FloatingChat = () => {
  const [isOpen, setIsOpen] = useState(false);
  // Loaded on first use, then kept so closing the window does not lose a waiting card.
  const [wasOpened, setWasOpened] = useState(false);

  useEffect(() => {
    if (!isOpen) return undefined;
    const closeOnEscape = (e) => e.key === 'Escape' && setIsOpen(false);
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [isOpen]);

  return (
    <>
      {wasOpened && (
        <div
          role="dialog"
          aria-label="MediFlow Assistant"
          className={`fixed z-40 inset-0 sm:inset-auto sm:bottom-6 sm:right-6 ${isOpen ? '' : 'hidden'}`}
        >
          <ChatWindow
            onClose={() => setIsOpen(false)}
            className="h-[100dvh] w-full sm:h-[600px] sm:max-h-[calc(100vh-3rem)] sm:w-[400px] sm:rounded-2xl sm:border sm:border-slate-200 shadow-2xl"
          />
        </div>
      )}
      {!isOpen && (
        <button
          type="button"
          onClick={() => {
            setWasOpened(true);
            setIsOpen(true);
          }}
          aria-label="Open MediFlow Assistant"
          className="fixed bottom-5 right-5 z-40 h-14 px-4 sm:pr-5 rounded-full bg-[#005A9C] hover:bg-[#00477D] text-white shadow-2xl flex items-center gap-2.5 font-bold text-sm"
        >
          <MessageCircle className="w-6 h-6" />
          <span className="hidden sm:inline">Ask Assistant</span>
        </button>
      )}
    </>
  );
};

/** The chat button on every page for patients, approved doctors and admins. */
const ChatWidget = () => {
  const { currentUser } = useAuth();
  const { pathname } = useLocation();

  if (!currentUser) return null;
  if (currentUser.role === 'doctor' && !currentUser.doctor_profile?.is_approved) return null;
  if (currentUser.preferences?.show_assistant === false) return null;
  // These pages already show the chat, or are for people who are signing in.
  if (pathname.endsWith('/ai-assistant') || pathname === '/login' || pathname.startsWith('/register')) return null;

  return <FloatingChat key={currentUser.id} />;
};

export default ChatWidget;
