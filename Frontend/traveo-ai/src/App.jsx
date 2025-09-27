import { useCallback, useState, useRef, useEffect } from "react";
import "./App.css";
import { searchTravelDeals } from "./services/travelService";

const PACKAGE_ICON = "🧳";
const CELEBRATION_ICON = "🎉";
const EMPTY_ICON = "😔";
const USER_AVATAR = "👤";
const BOT_AVATAR = "🤖";

function App() {
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const chatContainerRef = useRef(null);

  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop =
        chatContainerRef.current.scrollHeight;
    }
  }, [messages]);

  const fetchResults = useCallback(
    async (incomingQuery) => {
      const textToSearch =
        typeof incomingQuery === "string" ? incomingQuery : query;
      const trimmedQuery = textToSearch.trim();

      if (!trimmedQuery) return;

      setLoading(true);
      setMessages((prev) => [
        ...prev,
        { sender: "user", text: trimmedQuery, avatar: USER_AVATAR },
      ]);

      try {
        const response = await searchTravelDeals(trimmedQuery);
        setMessages((prev) => [
          ...prev,
          {
            sender: "bot",
            data: response,
            avatar: BOT_AVATAR,
            query: trimmedQuery,
          },
        ]);
      } catch (err) {
        const message =
          err instanceof Error
            ? err.message
            : "Something went wrong while fetching results.";
        setMessages((prev) => [
          ...prev,
          { sender: "bot", error: message, avatar: BOT_AVATAR },
        ]);
      } finally {
        setLoading(false);
        setQuery("");
      }
    },
    [query]
  );

  const handleSubmit = async (event) => {
    event.preventDefault();
    await fetchResults();
  };

  const handlePromptClick = async (prompt) => {
    await fetchResults(prompt);
  };

  return (
    <div className="app">
      <header className="app__header">
        <h1 className="app__title">Traveo AI</h1>
        <p className="app__subtitle">
          Your personal travel assistant. Ask me anything!
        </p>
      </header>

      <main className="app__main">
        <div className="chat-container" ref={chatContainerRef}>
          {messages.map((msg, index) => (
            <div key={index} className={`chat-message ${msg.sender}`}>
              <div className="chat-message__avatar">{msg.avatar}</div>
              <div className="chat-message__content">
                {msg.sender === "user" ? (
                  <p>{msg.text}</p>
                ) : msg.error ? (
                  <p className="results__error">{msg.error}</p>
                ) : (
                  <article className="results__card">
                    <header className="results__header">
                      <h2>{`${CELEBRATION_ICON} Here are your travel packages`}</h2>
                      <p className="results__timestamp">
                        {`Tailored for: ${msg.query}`}
                      </p>
                    </header>
                    <ResultsContent data={msg.data} />
                  </article>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="chat-message bot">
              <div className="chat-message__avatar">{BOT_AVATAR}</div>
              <div className="chat-message__content">
                <p className="results__status">
                  Looking up journeys tailored to you…
                </p>
              </div>
            </div>
          )}
        </div>

        <form className="chat-form" onSubmit={handleSubmit}>
          <input
            className="chat-form__input"
            type="text"
            placeholder="Tell us where you want to go..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            disabled={loading}
          />
          <button
            className="chat-form__submit"
            type="submit"
            disabled={loading}
          >
            {loading ? "..." : "Send"}
          </button>
        </form>
      </main>
    </div>
  );
}

function ResultsContent({ data }) {
  if (Array.isArray(data)) {
    if (data.length === 0) {
      return (
        <p className="results__empty">
          {`${EMPTY_ICON} No packages available right now. Try another search!`}
        </p>
      );
    }

    return (
      <ul className="results__list">
        {data.map((item, index) => (
          <li className="results__item" key={getKey(item, index)}>
            <ResultItem value={item} />
          </li>
        ))}
      </ul>
    );
  }

  if (typeof data === "object" && data !== null) {
    return (
      <div className="results__sections">
        {Object.entries(data).map(([sectionTitle, sectionValue]) => (
          <section className="results__section" key={sectionTitle}>
            <h3 className="results__section-title">
              {formatHeading(sectionTitle)}
            </h3>
            <ResultItem value={sectionValue} />
          </section>
        ))}
      </div>
    );
  }

  if (typeof data === "string") {
    return <p className="results__text">{data}</p>;
  }

  return <pre className="results__pre">{JSON.stringify(data, null, 2)}</pre>;
}

function ResultItem({ value }) {
  if (Array.isArray(value)) {
    return (
      <div className="results__grid">
        {value.map((item, index) => (
          <div key={getKey(item, index)} className="results__card-item">
            <ResultItem value={item} />
          </div>
        ))}
      </div>
    );
  }

  if (typeof value === "object" && value !== null) {
    return (
      <div className="results__package-card">
        {Object.entries(value)
          .filter(([label]) => label.toLowerCase() !== "id")
          .map(([label, val]) => (
            <div className="results__package-detail" key={label}>
              <strong>{`${getIconForLabel(label)} ${formatHeading(
                label
              )}:`}</strong>{" "}
              {renderPlainValue(val)}
            </div>
          ))}
      </div>
    );
  }

  return <span>{renderPlainValue(value)}</span>;
}

function getIconForLabel(label) {
  const lowerLabel = label.toLowerCase();
  if (lowerLabel.includes("price") || lowerLabel.includes("cost")) return "💰";
  if (lowerLabel.includes("duration") || lowerLabel.includes("time"))
    return "⏱️";
  if (lowerLabel.includes("location") || lowerLabel.includes("destination"))
    return "📍";
  if (lowerLabel.includes("name") || lowerLabel.includes("title")) return "🏷️";
  if (lowerLabel.includes("rating")) return "⭐";
  return PACKAGE_ICON;
}

function renderPlainValue(value) {
  if (typeof value === "string") {
    return value;
  }

  if (typeof value === "number") {
    return value.toLocaleString();
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  return JSON.stringify(value);
}

function formatHeading(text) {
  if (!text) return "";

  return text
    .replace(/[_-]+/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^\w/, (char) => char.toUpperCase());
}

function getKey(item, index) {
  if (item && typeof item === "object") {
    const identifier = item.id || item.slug || item.name || item.title;
    if (identifier) {
      return `${identifier}-${index}`;
    }
  }

  return index;
}

export default App;
