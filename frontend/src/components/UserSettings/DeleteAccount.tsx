import DeleteConfirmation from "./DeleteConfirmation"

const DeleteAccount = () => {
  return (
    <div className="max-w-md">
      <p className="text-sm text-muted-foreground">
        Elimina per sempre il tuo account e tutti i dati collegati.
      </p>
      <DeleteConfirmation />
    </div>
  )
}

export default DeleteAccount
