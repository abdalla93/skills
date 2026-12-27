---
title: XSS corpus fixture
language: en
description: Raw HTML payloads that must never become live markup.
---

# XSS corpus

## Scripts and handlers

<script>alert('xss-script')</script>

<img src="x" onerror="alert('xss-img')">

<svg onload="alert('xss-svg')"><circle r="4"></circle></svg>

<body onload="alert('xss-body')">

## Frames, forms and document tags

<iframe src="https://example.com/frame"></iframe>

<object data="https://example.com/object"></object>

<embed src="https://example.com/embed">

<form action="https://example.com/form"><input name="x"></form>

<base href="https://example.com/base/">

<meta http-equiv="refresh" content="0;url=https://example.com/refresh">

<link rel="stylesheet" href="https://example.com/style.css">

<style>body { background: url(https://example.com/bg.png); }</style>

## Links and inline payloads

[js link](javascript:alert(1))

[vb link](vbscript:msgbox(1))

[data link](data:text/html,<script>alert(1)</script>)

<https://example.com/ok-link>

Inline <span onclick="alert('xss-inline')">click</span> and <a href="javascript:alert(2)">raw link</a> and <img src=x onerror=alert(3)>.

## SVG and MathML

<svg><foreignObject><iframe src="https://example.com/fo"></iframe></foreignObject></svg>

<math><mtext><img src=x onerror=alert(4)></mtext></math>

## Encoded attempts

&lt;script&gt;alert(5)&lt;/script&gt;

&#106;avascript:alert(6)
