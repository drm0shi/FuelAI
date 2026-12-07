<?php
$app = require __DIR__ . '/../../../config/app.php';
$baseUrl = $app['base_url'];
?>
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= htmlspecialchars($app['name']) ?> · Distribución inteligente</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = { theme: { extend: { colors: { fuel: { 400:'#55e6c1', 500:'#21c9a6', 600:'#13a887' } }, fontFamily: { sans:['Inter','ui-sans-serif','system-ui'] } } } }
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">
  <link rel="stylesheet" href="<?= $baseUrl ?>/assets/css/fuelai.css">
</head>
<body class="min-h-screen text-slate-100">
<div class="ambient ambient-one"></div><div class="ambient ambient-two"></div><div class="grid-overlay"></div>
<div class="relative z-10 min-h-screen">
  <header class="topbar mx-auto max-w-[1600px] px-5 lg:px-8 py-5 flex items-center justify-between">
    <a href="<?= $baseUrl ?>/" class="flex items-center gap-3">
      <div class="brand-mark"><span>F</span><i></i></div>
      <div><div class="font-display text-xl font-bold tracking-tight">Fuel<span class="text-fuel-400">AI</span></div><div class="text-[10px] uppercase tracking-[.25em] text-slate-500">National distribution intelligence</div></div>
    </a>
    <nav class="hidden md:flex items-center gap-7 text-sm text-slate-400">
      <a class="nav-link active" href="<?= $baseUrl ?>/">Overview</a>
      <a class="nav-link" href="#map">Mapa GIS</a>
      <a class="nav-link" href="#forecast">Predicciones</a>
      <a class="nav-link" href="#model-lab">Modelos</a>
      <a class="nav-link" href="#data-import">Datos CSV</a>
      <a class="nav-link" href="#distribution">Distribución</a>
      <a class="nav-link" href="#scenarios">Escenarios</a>
    </nav>
    <div class="flex items-center gap-3"><span class="live-dot"></span><span class="hidden sm:inline text-xs text-slate-400">Sistema operativo</span><div class="avatar">FA</div></div>
  </header>
  <main class="mx-auto max-w-[1600px] px-5 lg:px-8 pb-12">
