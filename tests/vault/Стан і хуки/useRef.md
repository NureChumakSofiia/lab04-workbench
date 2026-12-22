---
tags: [react, hooks]
aliases: []
source: "https://react.dev/reference/react/useRef"
updated: 2026-12-17
---

# useRef

## Ключові положення

Хук useRef повертає об'єкт із властивістю current, значення якого зберігається між рендерами. На відміну від useState, зміна current не викликає повторного рендерингу. Досить часто useRef використовується для отримання доступу до DOM-елементів.

## Приклад

За допомогою useRef можна програмно встановити фокус на поле введення.

```jsx
const inputRef = useRef(null);

return (
    <>
        <input ref={inputRef} />
        <button onClick={() => inputRef.current.focus()}>
            Фокус
        </button>
    </>
);
```

## Пов'язані нотатки

[[useState]]
