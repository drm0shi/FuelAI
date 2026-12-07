<?php
namespace App\Core;

class Controller
{
    protected function view(string $name, array $data = []): void
    {
        $viewFile = __DIR__ . '/../Views/' . $name . '.php';

        if (!is_file($viewFile)) {
            throw new \RuntimeException("No se encontró la vista: {$name}");
        }

        // URL base de la aplicación.
        // Si no existe una constante BASE_URL, utiliza una cadena vacía.
        $data['baseUrl'] = $data['baseUrl'] ?? '';

        extract($data, EXTR_SKIP);

        require __DIR__ . '/../Views/layouts/header.php';
        require $viewFile;
        require __DIR__ . '/../Views/layouts/footer.php';
    }
}
