export async function logout(storage = localStorage, fetcher = fetch) {
    const token = storage.getItem('authToken')
    try {
        if (token) {
            await fetcher('/auth/api/logout/', {
                method: 'POST',
                headers: { Authorization: `Token ${token}` },
            })
        }
    } catch {
        // La sesión local también debe cerrarse si el servidor no está disponible.
    } finally {
        storage.removeItem('authToken')
        storage.removeItem('userData')
    }
}
