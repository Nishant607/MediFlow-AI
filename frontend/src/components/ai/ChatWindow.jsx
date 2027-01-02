import React, { useState, useEffect, useRef } from 'react';
import { Send, AlertTriangle, Bot, AlertCircle, Trash2, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { askAssistant, clearMessages, confirmAction, getMessageHistory } from '../../api/aiAssistantApi';
import { getApiError } from '../../utils/apiError';
import ChatBubble from './ChatBubble';

const ROLE_TEXT = {
  patient: {
    intro: 'I can find a doctor, show free times, book or cancel appointments, and explain your bills and prescriptions.',
    notice: 'I cannot diagnose or suggest medicine. In an emergency, call 112.',
    suggestions: [
      'Which doctors are available?',
      'I want to book an appointment',
      'When is my next appointment?',
      'Do I have any unpaid bills?',
    ],
  },
  doctor: {
    intro: 'I can show your schedule, your patients and their recorded history, and your reviews.',
    notice: 'I only report what the records say. Check important details in the record itself.',
    suggestions: [
      'How many appointments do I have today?',
      'Show my schedule for this week',
      'Show my patients',
      'How are my reviews?',
    ],
  },
  admin: {
    intro: 'I can show hospital numbers, appointments, unpaid bills and feedback, and prepare doctor approvals and reminders.',
    notice: 'Answers can contain mistakes. Check important details on the related page.',
    suggestions: [
      'Show today\'s hospital summary',
      'Which doctors are waiting for approval?',
      'Show unpaid bills',
      'Show today\'s appointments',
    ],
  },
};

let lastId = 0;
const newMessage = (fields) => {
  lastId += 1;
  return { id: `new-${lastId}`, created_at: new Date().toISOString(), ...fields };
};

/** The chat itself. Used in the floating window and, full size, on the AI Assistant pages. */
const ChatWindow = ({ onClose, className = 'h-[650px] max-h-[80vh] rounded-2xl border border-slate-200/90 shadow-clinic-md' }) => {
  const { role } = useAuth();
  const text = ROLE_TEXT[role] || ROLE_TEXT.patient;
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');
  const listRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const data = await getMessageHistory();
        setMessages(Array.isArray(data) ? data : data.results || []);
      } catch (err) {
        setError(getApiError(err, 'Could not load your earlier messages.'));
      } finally {
        setLoadingHistory(false);
      }
    };
    fetchHistory();
  }, []);

  useEffect(() => {
    // Scrolls only the message list, not the page behind it.
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages, isSending, error]);

  const busy = isSending || loadingHistory;

  const send = async (value) => {
    const userText = value.trim();
    if (!userText || busy) return;

    const userMessage = newMessage({ role: 'user', content: userText });
    setInput('');
    setError('');
    setMessages((prev) => [...prev, userMessage]);
    setIsSending(true);
    try {
      const { reply, actions } = await askAssistant(userText);
      setMessages((prev) => [...prev, newMessage({ role: 'assistant', content: reply, actions })]);
    } catch (err) {
      // Put the text back so it does not have to be typed again.
      setMessages((prev) => prev.filter((message) => message.id !== userMessage.id));
      setInput(userText);
      setError(
        err.response?.status === 429
          ? 'Too many messages. Please wait a minute and try again.'
          : getApiError(err, 'The message could not be sent. Please try again.')
      );
    } finally {
      setIsSending(false);
      inputRef.current?.focus();
    }
  };

  const updateAction = (messageId, index, changes) =>
    setMessages((prev) =>
      prev.map((message) =>
        message.id === messageId
          ? { ...message, actions: message.actions.map((a, i) => (i === index ? { ...a, ...changes } : a)) }
          : message
      )
    );

  const handleConfirm = async (messageId, index) => {
    const action = messages.find((message) => message.id === messageId).actions[index];
    updateAction(messageId, index, { status: 'working', error: '' });
    try {
      updateAction(messageId, index, { status: 'done', result: await confirmAction(action) });
    } catch (err) {
      updateAction(messageId, index, {
        status: 'waiting',
        error: getApiError(err, 'This could not be done. Please try again.'),
      });
    }
  };

  const handleClear = async () => {
    if (!window.confirm('Delete this whole chat?')) return;
    try {
      await clearMessages();
      setMessages([]);
      setError('');
    } catch (err) {
      setError(getApiError(err, 'The chat could not be deleted. Please try again.'));
    }
  };

  return (
    <div className={`flex flex-col bg-white overflow-hidden ${className}`}>
      <div className="bg-[#005A9C] text-white px-4 py-3 flex items-center gap-3">
        <Bot className="w-5 h-5 shrink-0" />
        <span className="flex-1 font-bold text-sm font-display">MediFlow Assistant</span>
        {messages.length > 0 && (
          <button
            type="button"
            onClick={handleClear}
            disabled={busy}
            aria-label="Delete chat"
            title="Delete chat"
            className="p-1.5 rounded-lg hover:bg-white/15 disabled:opacity-50"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        )}
        {onClose && (
          <button type="button" onClick={onClose} aria-label="Close chat" className="p-1.5 rounded-lg hover:bg-white/15">
            <X className="w-5 h-5" />
          </button>
        )}
      </div>

      <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 text-amber-900 text-[11px] leading-snug flex items-start gap-2">
        <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-px" />
        <span>{text.notice} Messages are processed by an outside AI service (Groq).</span>
      </div>

      <div ref={listRef} aria-live="polite" className="flex-1 min-h-0 p-4 overflow-y-auto bg-[#F8FAFC]">
        {loadingHistory ? (
          <p className="text-center py-12 text-slate-500 text-xs">Loading your chat...</p>
        ) : messages.length === 0 ? (
          <div className="text-center py-6 max-w-sm mx-auto">
            <div className="w-12 h-12 rounded-full bg-blue-50 border border-blue-100 flex items-center justify-center text-[#005A9C] mx-auto">
              <Bot className="w-6 h-6" />
            </div>
            <p className="font-bold text-slate-800 font-display mt-3">How can I help?</p>
            <p className="text-xs text-slate-500 leading-relaxed mt-1.5">{text.intro}</p>
            <p className="text-xs text-slate-500 mt-1.5">You can write in English, Hindi or Hinglish.</p>
            <div className="flex flex-col gap-2 mt-4">
              {text.suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => send(suggestion)}
                  className="text-left text-xs font-semibold text-[#005A9C] bg-white border border-slate-200 hover:border-[#005A9C] rounded-xl px-3.5 py-2.5"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message) => (
            <ChatBubble
              key={message.id}
              message={message}
              onConfirm={handleConfirm}
              onDismiss={(messageId, index) => updateAction(messageId, index, { status: 'dismissed', error: '' })}
            />
          ))
        )}

        {isSending && (
          <div className="inline-flex items-center gap-2 bg-white px-4 py-3 my-2 rounded-2xl rounded-bl-sm border border-slate-200 text-xs text-slate-500">
            <Bot className="w-3.5 h-3.5 text-[#005A9C]" />
            Checking...
            <span className="flex gap-1">
              <span className="w-1.5 h-1.5 bg-[#005A9C] rounded-full animate-bounce [animation-delay:-0.3s]" />
              <span className="w-1.5 h-1.5 bg-[#005A9C] rounded-full animate-bounce [animation-delay:-0.15s]" />
              <span className="w-1.5 h-1.5 bg-[#005A9C] rounded-full animate-bounce" />
            </span>
          </div>
        )}

        {error && (
          <div role="alert" className="bg-rose-50 border border-rose-200 text-rose-700 p-3 rounded-xl text-xs mt-2 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            {error}
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="p-3 border-t border-slate-200 flex gap-2"
      >
        <input
          ref={inputRef}
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          aria-label="Your message"
          placeholder="Type your message..."
          maxLength={1000}
          className="flex-1 min-w-0 bg-slate-50 text-slate-800 placeholder-slate-400 px-4 py-2.5 rounded-xl border border-slate-300 text-base sm:text-sm focus:outline-none focus:border-[#005A9C] focus:ring-2 focus:ring-[#005A9C]/15"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          aria-label="Send message"
          className="bg-[#005A9C] hover:bg-[#00477D] disabled:opacity-50 text-white px-4 rounded-xl"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
};

export default ChatWindow;
