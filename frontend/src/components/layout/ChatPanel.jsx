import { useEffect, useRef, useState } from 'react'
import { Bot, Send, Trash2 } from 'lucide-react'
import { useChat } from '../../hooks/useChat'
import ChatMessage from '../chat/ChatMessage'
import SuggestedPrompts from '../chat/SuggestedPrompts'
import TypingIndicator from '../chat/TypingIndicator'
import {
  DatePickerDropdown,
  TimePickerDropdown,
  formatLocalDateKey,
} from '../common/DateTimePickers'

function pad2(num) {
  return String(num).padStart(2, '0')
}

function toIsoTarget(dateStr, timeStr) {
  if (!dateStr && !timeStr) return null
  const now = new Date()
  const d = dateStr || formatLocalDateKey(now)
  const t = timeStr || `${pad2(now.getHours())}:${pad2(now.getMinutes())}`
  const dt = new Date(`${d}T${t}:00`)
  return Number.isNaN(dt.getTime()) ? null : dt.toISOString()
}

export default function ChatPanel({ onQuerySubmitted }) {
  const [draft, setDraft] = useState('')
  const [chatDate, setChatDate] = useState('')
  const [chatTime, setChatTime] = useState('')
  const messagesEndRef = useRef(null)
  const {
    sessionId,
    messages,
    isLoading,
    error,
    sendMessage,
    retryLastMessage,
    clearConversation,
  } = useChat()

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])

  async function submitMessage(content = draft) {
    if (!content.trim()) return
    setDraft('')
    const targetDatetime = toIsoTarget(chatDate, chatTime)
    await sendMessage(content, targetDatetime ? { targetDatetime } : {})
    onQuerySubmitted?.()
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      submitMessage()
    }
  }

  return (
    <section className="chat-panel" aria-label="AI assistant">
      <header className="chat-header">
        <div className="assistant-avatar">
          <Bot size={18} />
        </div>
        <div>
          <h2>AI Assistant</h2>
          <p>Weather-aware navigation</p>
        </div>
        <button
          type="button"
          className="chat-clear-button"
          onClick={clearConversation}
          disabled={isLoading}
          aria-label="Clear conversation"
          title="Clear conversation"
        >
          <Trash2 size={15} />
        </button>
        <span className="session-label" title={sessionId}>Session</span>
      </header>

      <div className="chat-content">
        {messages.length === 0 ? (
          <div className="chat-empty">
            <div className="assistant-avatar large">
              <Bot size={22} />
            </div>
            <h3>Welcome to WeatherGPT</h3>
            <p>I can help plan journeys, understand weather conditions, and monitor travel risks.</p>
            <SuggestedPrompts
              onSelect={(prompt) => submitMessage(prompt)}
              disabled={isLoading}
            />
          </div>
        ) : (
          <div className="chat-messages">
            {messages.map((message) => (
              <ChatMessage key={message.message_id} message={message} />
            ))}
          </div>
        )}
        {isLoading && <TypingIndicator />}
        {error && (
          <div className="chat-error">
            <span>{error.message}</span>
            {error.code !== 'NETWORK_ERROR' && (
              <button type="button" onClick={retryLastMessage}>Retry</button>
            )}
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="chat-datetime-bar" aria-label="Optional date and time for assistant query">
        <DatePickerDropdown
          value={chatDate}
          onChange={setChatDate}
          placeholder="Date"
          ariaLabel="Assistant query date (optional)"
          disabled={isLoading}
        />
        <TimePickerDropdown
          value={chatTime}
          onChange={setChatTime}
          placeholder="Time"
          ariaLabel="Assistant query time (optional)"
          disabled={isLoading}
        />
      </div>

      <form
        className="chat-form"
        onSubmit={(event) => {
          event.preventDefault()
          submitMessage()
        }}
      >
        <textarea
          rows="2"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isLoading}
          placeholder="Ask about weather or routes..."
          aria-label="Chat message"
        />
        <button type="submit" aria-label="Send message" disabled={isLoading}>
          <Send size={18} />
        </button>
      </form>
    </section>
  )
}
