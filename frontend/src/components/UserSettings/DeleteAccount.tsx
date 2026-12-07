import DeleteConfirmation from "./DeleteConfirmation"

const DeleteAccount = () => {
  return (
    <div className="max-w-md mt-4 rounded-[10px] border border-destructive/50 p-4">
      <h3 className="font-semibold text-destructive">Elimina account</h3>
      <p className="mt-1 text-sm text-muted-foreground">
        Elimina per sempre il tuo account e tutti i dati collegati.
      </p>
      <DeleteConfirmation />
    </div>
  )
}

export default DeleteAccount
