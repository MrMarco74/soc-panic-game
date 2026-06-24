<?php

declare(strict_types=1);

final class Router
{
    /** @var array<int,array{0:string,1:string,2:callable}> */
    private array $routes = [];

    public function add(string $method, string $pattern, callable $handler): void
    {
        $this->routes[] = [$method, $pattern, $handler];
    }

    public function dispatch(string $method, string $path): void
    {
        foreach ($this->routes as [$m, $pattern, $handler]) {
            if ($m !== $method) {
                continue;
            }
            if (preg_match($pattern, $path, $matches)) {
                try {
                    $handler($matches);
                } catch (RuntimeException $e) {
                    Response::error($e->getMessage(), 400);
                } catch (Throwable $e) {
                    error_log((string)$e);
                    Response::error('Internal server error', 500);
                }
                return;
            }
        }
        Response::error('Not found', 404);
    }
}
