</main>
  <footer class="mx-auto max-w-[1600px] px-5 lg:px-8 pb-8 flex flex-col sm:flex-row justify-between gap-2 text-xs text-slate-600">
    <span>FuelAI · Prototipo académico de apoyo a decisiones</span>
    <span>Los datos de demostración son sintéticos y no representan cifras oficiales.</span>
  </footer>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
<script>window.FUELAI_CONFIG = { apiUrl: <?= json_encode($app['api_url']) ?>, baseUrl: <?= json_encode($baseUrl) ?>, importUrl: <?= json_encode($baseUrl . '/api/import-csv') ?>, mapDataUrl: <?= json_encode($baseUrl . '/api/map-data') ?>, importHistoryUrl: <?= json_encode($baseUrl . '/api/import-history') ?>, csrfToken: <?= json_encode($_SESSION['csrf_token'] ?? '') ?> };</script>
<script src="<?= $baseUrl ?>/assets/js/app.js"></script>
</body></html>
