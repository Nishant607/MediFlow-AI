import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { User, Bot, AlertOctagon } from 'lucide-react';
import ActionCard from './ActionCard';

// Start of the backend's emergency reply; also recognises it in saved history.
const EMERGENCY_START = 'This may be a medical emergency.';

const ChatBubble = ({ message, onConfirm, onDismiss }) => {
  const isUser = message.role === 'user';
  const isEmergency = !isUser && Boolean(message.content?.startsWith(EMERGENCY_START));
  const timeString = message.created_at
    ? new Date(message.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : '';

  return (
    <motion.div
      initial={{ opacity: 0, y: 10, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      className={`flex flex-col ${isUser ? 'items-end' : 'items-start'} my-2.5`}
    >
      <div
        className={`max-w-[88%] px-4 py-3 rounded-2xl text-sm leading-relaxed shadow-sm ${
          isUser
            ? 'bg-[#005A9C] text-white rounded-br-sm'
            : isEmergency
            ? 'bg-rose-50 text-rose-950 border-2 border-rose-300 rounded-bl-sm'
            : 'bg-white text-slate-800 border border-slate-200/90 rounded-bl-sm'
        }`}
      >
        <div
          className={`font-semibold text-[11px] mb-1 flex items-center gap-1.5 font-display ${
            isUser ? 'text-white/80' : 'text-[#005A9C]'
          }`}
        >
          {isUser ? <User className="w-3.5 h-3.5" /> : <Bot className="w-3.5 h-3.5" />}
          {isUser ? 'You' : 'MediFlow Assistant'}
        </div>
        <div className="whitespace-pre-wrap break-words">{message.content}</div>
        {isEmergency && (
          <div className="mt-3 flex flex-wrap gap-2">
            <a
              href="tel:112"
              className="inline-flex items-center gap-2 bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold px-3.5 py-2 rounded-xl"
            >
              <AlertOctagon className="w-4 h-4" />
              Call 112
            </a>
            <Link
              to="/patient/emergency"
              className="inline-flex items-center bg-white border border-rose-300 text-rose-700 text-xs font-bold px-3.5 py-2 rounded-xl"
            >
              View Emergency Contacts
            </Link>
          </div>
        )}
      </div>

      {message.actions?.map((action, index) => (
        <ActionCard
          key={`${action.type}-${index}`}
          action={action}
          onConfirm={() => onConfirm(message.id, index)}
          onDismiss={() => onDismiss(message.id, index)}
        />
      ))}

      {timeString && <span className="text-[10px] text-slate-400 mt-1 px-1 font-mono">{timeString}</span>}
    </motion.div>
  );
};

export default ChatBubble;
