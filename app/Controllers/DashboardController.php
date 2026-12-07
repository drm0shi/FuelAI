<?php
namespace App\Controllers;
use App\Core\Controller;
use App\Models\Dashboard;
class DashboardController extends Controller {
    public function index(): void {
        $model = new Dashboard();
        $this->view('dashboard/index', [
            'summary' => $model->summary(),
            'departments' => $model->departments(),
            'fuels' => $model->fuelTypes(),
        ]);
    }
}
