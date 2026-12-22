---
tags: [react, performance]
aliases: []
source: "https://react.dev/reference/react/useCallback"
updated: 2026-12-17
---

# useCallback

## Ключові положення

Хук useCallback зберігає посилання на функцію між рендерами, поки її залежності залишаються незмінними. На відміну від useMemo, він зберігає саму функцію, а не результат її виконання. Це може бути корисно при передачі функції компоненту, оптимізованому за допомогою React.memo.

## Приклад

Функцію обробки вибору товару можна передавати дочірньому компоненту без зайвої зміни посилання на неї.

```jsx
const handleSelect = useCallback((id) => {
    setSelected(id);
}, []);

<ProductList onSelect={handleSelect} />
```

## Пов'язані нотатки

[[React.memo]]
