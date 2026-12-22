---
tags: [react, components]
aliases: []
source: "https://react.dev/learn/writing-markup-with-jsx"
updated: 2026-12-17
---

# JSX

## Ключові положення

JSX — це розширення синтаксису JavaScript, яке дозволяє описувати інтерфейс за допомогою розмітки, схожої на HTML. Вирази JavaScript записуються у фігурних дужках. Усі теги мають бути закриті, а декілька елементів потрібно об'єднати спільним батьківським елементом або Fragment. Замість class використовується className.

## Приклад

Значення змінної можна вивести безпосередньо в розмітці.

```jsx
const name = "Anna";
return <p className="greeting">Привіт, {name}!</p>;
```

## Пов'язані нотатки

[[Семантичний HTML]]
